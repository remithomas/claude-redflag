mkdir -p docs/task-gw/rap-2725 && cat > docs/task-gw/rap-2725/README.md <<'EOF'
# Releasing approval responses on the Clearing cluster

One-off step for the first deploy of the release carrying
[RAP-2725](https://weareadaptive.atlassian.net/browse/RAP-2725) to each environment. Later deploys need none of it.

## What changes

The Clearing cluster now answers `ClearingAccountService` `create`, `update`, `setDesignation` and
`clearDesignation`, `createAdminUser` and `mergeAdminUser`, `createCustomerUser` and `mergeCustomerUser`,
`createInstitution` and `mergeInstitution`, `createNewVersionAsset`, `ClearingLedgerService.post` and
`ClearingTradeService.createManualTrade` with a response carrying the `approvalId`. Before, it answered them with
nothing.

## Release

A node on this version that replays a log tail written by the previous version publishes egress the previous
version did not, and Hydra stops it at the first difference. **Upgrade the Clearing cluster from a clean-shutdown
snapshot**: stop the cluster cleanly on the old version, so the snapshot covers the whole log, then start it on the
new version. Exchange/Broker is not affected.
EOF
python3 - <<'EOF'
p='docs/README.md'
s=open(p).read()
anchor="  audit row: upgrade the Exchange/Broker cluster from a clean-shutdown snapshot (RAP-2476)\n"
assert s.count(anchor)==1
s=s.replace(anchor, anchor+"- [task-gw/rap-2725/README.md](task-gw/rap-2725/README.md) — release runbook for the Clearing approval responses:\n  upgrade the Clearing cluster from a clean-shutdown snapshot (RAP-2725)\n")
open(p,'w').write(s)
EOF
git diff docs/README.md && ./gradlew -q documentationIndexCheck 2>&1 | tail -5; echo exit=$?
