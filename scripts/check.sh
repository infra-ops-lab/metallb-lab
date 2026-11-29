#!/usr/bin/env bash
# Runs a client container on the kind network and checks every Service from outside the cluster.
# Usage: scripts/check.sh            (curl each VIP, show the ARP table)
#        scripts/check.sh failover   (also stop the node that owns 172.18.255.200 and time the switch)
set -euo pipefail

docker rm -f lb-client >/dev/null 2>&1 || true
docker run -d --name lb-client --network kind nicolaka/netshoot:v0.13 sleep 3600 >/dev/null

echo "== Services"
kubectl get svc -o wide

for u in 172.18.255.200 172.18.255.210 172.18.255.240 172.18.255.215:8080 172.18.255.215:9090 172.18.255.201; do
  echo "== curl $u"
  docker exec lb-client curl -s -m3 "http://$u/" | grep -E "Hostname|RemoteAddr"
done

echo "== client ARP table (which MAC answers for each VIP)"
docker exec lb-client ip neigh | grep 172.18.255 || true
echo "== node MACs"
for n in lb-lab-control-plane lb-lab-worker lb-lab-worker2; do
  echo "$n $(docker exec "$n" cat /sys/class/net/eth0/address)"
done
echo "== which node announces each Service"
kubectl get events --field-selector reason=nodeAssigned -o custom-columns=SVC:.involvedObject.name,MSG:.message

if [[ "${1:-}" == "failover" ]]; then
  owner=$(kubectl get events --field-selector reason=nodeAssigned,involvedObject.name=web-auto \
    -o jsonpath='{.items[-1:].message}' | sed -E 's/.*node "([^"]+)".*/\1/')
  echo "== failover: stopping $owner (owns 172.18.255.200)"
  docker stop "$owner" >/dev/null
  start=$(date +%s)
  until docker exec lb-client curl -s -m1 http://172.18.255.200/ | grep -q Hostname; do sleep 1; done
  echo "recovered after $(( $(date +%s) - start ))s"
  docker exec lb-client curl -s http://172.18.255.200/ | grep -E "Hostname|RemoteAddr"
  docker start "$owner" >/dev/null
  echo "$owner started again"
fi

docker rm -f lb-client >/dev/null
