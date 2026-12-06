# Incident Runbook

Alerts from the plant monitoring system carry a fault code. Find the code, follow the action, then log it in the incident tracker.

| Code | Meaning | Action |
|---|---|---|
| QX-7311 | Sensor gateway timeout | Restart the gateway service and wait 2 minutes |
| QX-7459 | Pump controller overheating | Shut the pump down within **5 minutes** and call the on-call engineer at **extension 4417** |
| QX-7522 | Disk almost full on the log server | Rotate logs, then delete archives older than 30 days |
| QX-7581 | Backup job failed | Re-run the backup manually and notify the data team |

## Severity levels

Severity 1 means a customer-facing outage: page the on-call engineer immediately and open a bridge call. Severity 2 means degraded performance: respond within 1 hour. Severity 3 means cosmetic issues: handle them in the next sprint.

## After the incident

Write a post-incident review within 3 working days.
