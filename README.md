# Rebound

**A small Platform as a Service on AWS that deploys a team's web apps with their own PostgreSQL database, and
proves every backup can be restored.**

**Live dashboard: https://d2mwzz4cj5ikyf.cloudfront.net** (sign in with a team account; deployed apps at
`/apps/<name>` respond while the cluster is up).

CMPS 297U Cloud Computing, Group 4: Jason Keyrouz · Abdulrahman Kaddoura · Ahmad Marjeh · Adam Al Khatib.

## What it does

A team member signs in to one dashboard (Amazon Cognito) and can:

- **Deploy** an app from an approved GitHub repository and get a URL and a private PostgreSQL database.
- **Release safely**: GitHub Actions tests, builds and scans every release (ECR scan; serious vulnerabilities block
  it) and takes a safety backup before it goes live.
- **Back up** on demand or nightly. Each backup is stored encrypted in S3 (KMS) together with the app version it
  came from.
- **Restore** a backup into a new database, served at a separate recovery URL and checked (row count and content)
  before anyone relies on it.
- **Undo a deploy**, rolling back code and data together, and run a **recovery drill** that re-tests the newest
  backup.
- **Scale**: each app has a Horizontal Pod Autoscaler (1 to 5 pods).
- **Watch**: failed operations alert the team by email (SQS, CloudWatch, SNS); an activity log and a costs page
  (Cost Explorer, AWS Budgets) are in the dashboard.

## Architecture

```
Team member ──▶ CloudFront (HTTPS) ──▶ S3 (dashboard)
                      │
                      ▼  /api, /apps/<name>
               Application Load Balancer
                      │
     ┌────────────────┴──── Amazon EKS (2 EC2 nodes, private subnets) ────┐
     │  platform API + worker   app pods (HPA 1-5)   backup/restore Jobs  │
     └───────────────────────────────┬──────────────────────┬────────────┘
                                     ▼                      ▼
                       RDS PostgreSQL (one DB +      S3 backups (KMS)
                       login per app)

GitHub Actions (OIDC) ──▶ ECR (scan on push) ──▶ rolling update on EKS
```

Everything is built with Terraform in two stacks: `infra/foundation/` (always on: KMS, S3, ECR, Cognito,
CloudFront, SQS/SNS, CI role, budgets, CloudTrail) and `infra/cluster/` (per work session: VPC, EKS, RDS, ALB
controller, IRSA roles). Details: [docs/architecture.md](docs/architecture.md). Cost estimate:
[docs/cost.md](docs/cost.md).

## Repository layout

| Folder | What lives there |
| --- | --- |
| `infra/` | Terraform stacks and the session scripts `scripts/up.sh` / `scripts/down.sh` |
| `.github/workflows/` | CI/CD: test, build, ECR scan, safety backup, deploy to EKS |
| `deploy/` | Generic app template (Deployment, Service, Ingress, HPA) and the deploy scripts |
| `api/` | Platform API (Node 20 + Express) and its Kubernetes manifest |
| `dashboard/` | React dashboard, hosted on S3 + CloudFront |
| `jobs/backup-restore/` | Backup, restore, provision and isolation-check jobs (pg_dump to S3, restore into a new DB) |
| `sample-apps/notes-app/` | Sample Node.js + PostgreSQL app used for the demo (seeds 120 notes) |
| `loadtest/` | k6 load test as a Kubernetes Job, with recorded HPA results |
| `docs/` | Architecture and cost estimate |

## Run it on AWS

Prerequisites: an AWS account and CLI credentials, Terraform, kubectl, Docker, Node 20, Git Bash on Windows.
First-time setup of the foundation stack: [infra/README.md](infra/README.md).

```bash
infra/scripts/up.sh     # ~20-25 min: cluster, images, databases, notes-app, API, CloudFront, dashboard
# ... use the dashboard at the CloudFront URL it prints ...
infra/scripts/down.sh   # ~10-15 min: destroys the per-session cluster stack
```

The cluster bills by the hour (≈ $0.38/h), so always run `down.sh` at the end of a session.

## Run parts locally

```bash
cd dashboard && npm install && npm run dev                       # dashboard in mock mode
cd sample-apps/notes-app && docker compose up --build -d         # notes-app at http://localhost:3000/apps/notes-app/
bash jobs/backup-restore/demo-local.sh --fresh                   # full backup → data loss → restore drill
```

Tests: `npm test` in `api/` and `sample-apps/notes-app/`.
