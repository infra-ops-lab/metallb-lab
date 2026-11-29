# Kubernetes LoadBalancer on Bare Metal: What Actually Happens to Your Traffic?

On a cloud cluster, a `type: LoadBalancer` Service gets an external IP from the cloud provider.
On your own servers there is no provider, so nothing hands out an IP and the Service waits forever:

```
NAME   TYPE           CLUSTER-IP     EXTERNAL-IP   PORT(S)
web    LoadBalancer   10.96.12.34    <pending>     80:31331/TCP
```

[MetalLB](https://metallb.io) fills that gap. This repo shows how it works, the four ways to give a
Service its IP, and what the traffic actually does on the way in and out of the cluster.
Every manifest and every output here comes from a real run on a 3-node kind cluster.

**Website:** <https://infra-ops-lab.github.io/metallb-lab/>, with an
[interactive traffic flow](docs/flow.html) you can step through (Cluster, Local, node failure).

## How traffic flows

![MetalLB traffic flow with externalTrafficPolicy Cluster](docs/traffic-cluster.svg)

MetalLB runs two small components:

- **controller** watches for LoadBalancer Services and picks a free IP from a pool you define.
- **speaker** runs on every node and tells the network where that IP lives. In **L2 mode** one node
  answers ARP requests for the IP. In **BGP mode** nodes announce routes to your router, which can
  spread traffic across nodes.

MetalLB only attracts traffic to a node. From there, kube-proxy forwards it to a pod, exactly as it
does for a NodePort.

## Try it

You need Docker, [kind](https://kind.sigs.k8s.io) and kubectl.

```bash
kind create cluster --config kind.yaml --image kindest/node:v1.36.1
kubectl apply -f https://raw.githubusercontent.com/metallb/metallb/v0.15.2/config/manifests/metallb-native.yaml
kubectl -n metallb-system wait --for=condition=ready pod --all --timeout=180s

kubectl apply -f manifests/01-pools.yaml
kubectl apply -f manifests/02-app.yaml -f manifests/03-services.yaml

scripts/check.sh            # curl every VIP from a client outside the cluster
scripts/check.sh failover   # also stop the node that owns an IP and time the switch
```

kind's Docker network is `172.18.0.0/16` here. If yours differs (`docker network inspect kind`),
change the addresses in `01-pools.yaml` and `03-services.yaml`.

## Step 1: a pool and an advertisement

Pick a range in your node subnet that DHCP will never hand out.
[`manifests/01-pools.yaml`](manifests/01-pools.yaml) creates two pools and announces both in L2 mode:

```yaml
kind: IPAddressPool
metadata: { name: general, namespace: metallb-system }
spec:
  addresses: [172.18.255.200-172.18.255.220]
---
kind: IPAddressPool
metadata: { name: reserved, namespace: metallb-system }
spec:
  addresses: [172.18.255.240/29]
  autoAssign: false        # only used when a Service asks for it
---
kind: L2Advertisement
metadata: { name: l2, namespace: metallb-system }
spec:
  ipAddressPools: [general, reserved]
```

## Step 2: four ways to give a Service its IP

All four are in [`manifests/03-services.yaml`](manifests/03-services.yaml).

| # | Way | What you add to the Service | Use it when |
|---|-----|-----------------------------|-------------|
| 1 | Automatic | nothing, just `type: LoadBalancer` | you don't care which IP |
| 2 | Fixed IP | `metallb.io/loadBalancerIPs: 172.18.255.210` | DNS or a firewall already points at an address |
| 3 | Named pool | `metallb.io/address-pool: reserved` | you keep a pool for special Services (`autoAssign: false`) |
| 4 | Shared IP | `metallb.io/allow-shared-ip: <key>` + the same IP | two Services on one IP, different ports |

`spec.loadBalancerIP` is deprecated in Kubernetes. Use the `metallb.io/loadBalancerIPs` annotation instead.

Result:

```
$ kubectl get svc
NAME           TYPE           EXTERNAL-IP      PORT(S)
web-auto       LoadBalancer   172.18.255.200   80:31331/TCP
web-fixed      LoadBalancer   172.18.255.210   80:32373/TCP
web-reserved   LoadBalancer   172.18.255.240   80:31302/TCP
web-http       LoadBalancer   172.18.255.215   8080:32593/TCP
web-alt        LoadBalancer   172.18.255.215   9090:32180/TCP
web-local      LoadBalancer   172.18.255.201   80:32661/TCP
```

The client's ARP table shows which node owns each IP. The MACs match the nodes MetalLB reports:

```
$ ip neigh | grep 172.18.255
172.18.255.200 dev eth0 lladdr 9e:7a:fb:ec:ee:fb REACHABLE    # lb-lab-worker
172.18.255.210 dev eth0 lladdr 22:02:df:08:71:e8 REACHABLE    # lb-lab-worker2
172.18.255.215 dev eth0 lladdr 22:02:df:08:71:e8 REACHABLE
172.18.255.240 dev eth0 lladdr 22:02:df:08:71:e8 REACHABLE

$ kubectl get events --field-selector reason=nodeAssigned
web-auto       announcing from node "lb-lab-worker" with protocol "layer2"
web-fixed      announcing from node "lb-lab-worker2" with protocol "layer2"
```

## Step 3: Cluster or Local, who sees the client IP?

`externalTrafficPolicy` decides whether traffic may hop to another node.

![MetalLB traffic flow with externalTrafficPolicy Local](docs/traffic-local.svg)

|                           | Cluster (default)              | Local                                   |
|---------------------------|--------------------------------|-----------------------------------------|
| Which pods get traffic    | any pod, on any node           | only pods on the node that received it  |
| Client IP seen by the pod | lost, the pod sees a node IP   | kept                                    |
| Extra hop                 | possible                       | never                                   |
| Which node announces      | any healthy node               | only a node with a ready pod            |

From the run (the client is `172.18.0.2`):

```
# Cluster: the pod sees worker-1's IP, not the client
Hostname: web-5b8b4c4497-rjmb2
RemoteAddr: 172.18.0.9:23198

# Local: the pod sees the real client
Hostname: web-5b8b4c4497-phzxs
RemoteAddr: 172.18.0.2:44398
```

## Step 4: what happens when a node dies

![MetalLB failover in L2 mode](docs/traffic-failover.svg)

```
== failover: stop lb-lab-worker (announces .200)
recovered after 1s
Hostname: web-5b8b4c4497-rjmb2
RemoteAddr: 10.244.2.1:31538
172.18.255.200 dev eth0 lladdr 22:02:df:08:71:e8 DELAY      # now worker2's MAC
```

A second run took 2s. Both were a clean `docker stop`. A hard crash takes longer, because the speakers first have to notice
the node is gone, and clients have to pick up the new ARP entry.

## Before production

- **L2 mode gives failover, not node load balancing.** One node owns each IP and carries all of its
  incoming traffic. If you need traffic spread across nodes, use BGP mode with your router.
- **kube-proxy in IPVS mode** needs `strictARP: true`, or every node answers ARP for the IP.
- **Keep the pool out of DHCP** and inside the subnet your nodes live on. L2 mode cannot announce an
  IP across a router.
- **Local policy needs pods spread across nodes.** If every pod sits on one node, that node gets all
  the traffic. `02-app.yaml` uses a topology spread constraint for this.

## Files

```
kind.yaml                     3-node kind cluster
manifests/01-pools.yaml       two IPAddressPools + L2Advertisement
manifests/02-app.yaml         2-replica whoami app, spread across nodes
manifests/03-services.yaml    the four ways + a Local-policy Service
scripts/check.sh              curl every VIP from outside, show ARP owners, optional failover test
scripts/scene.py              the shared diagram (neon style) used by every animation
scripts/make_svgs.py          regenerates the animated diagrams in docs/
scripts/build_flow.py         builds docs/flow.html from the full interactive page
scripts/readme_to_index.sh    builds the website home page from this README
docs/flow.html                interactive traffic flow (website)
mkdocs.yml, .github/          website build, published to GitHub Pages
```

Clean up: `kind delete cluster --name lb-lab`

Tested with kind v1.36.1, Kubernetes v1.36.1 and MetalLB v0.15.2.
