# AWS IT Support Agent — Setup Guide, Part 2
## From ECR image `v1` to PostgreSQL, networking and Secrets Manager

**Scope:** This guide starts **after** you have successfully built and pushed `it-support-agent-api:v1` to Amazon ECR. It covers only the AWS steps we performed afterward. **ECS has not been deployed yet.**

**Region used:** Sydney — `ap-southeast-2`  
**AWS account type:** AWS Free plan (credit-based, not unlimited free resources)  
**Project:** Google ADK + FastAPI IT Support Agent, with PostgreSQL for session persistence.

> **Before following the steps:** Use your own account's region, VPC ID, database endpoint and secret values. The example resource names below reproduce our project, but actual IDs vary. Never commit passwords, secrets or `.env` to GitHub. Check current AWS pricing and your credit balance before creating billable resources.

---

## 0. Starting point: What was already completed?

1. Open the **AWS Console**, select region **Asia Pacific (Sydney) / `ap-southeast-2`**.
2. In the top search bar, type **ECR** → choose **Elastic Container Registry** → **Private repositories**.
3. Open **`it-support-agent-api`** → **Images** → verify tag **`v1`**.

**Why this matters:** ECR stores our built Docker image; it does **not** run the application. Our next goal is to prepare a database and network access for a future ECS container that runs this image.

**Target runtime flow:**

```text
GitHub source → CodeBuild → ECR image (v1) [DONE]
                                      ↓
                              ECS + Fargate [NOT YET]
                                      ↓
                            FastAPI / Google ADK
                                      ↓  TCP 5432
                            RDS PostgreSQL [DONE]

Secrets Manager → ECS injects DATABASE_URL [STORAGE SET UP; INJECTION NOT YET]
```

---

## 1. Create the PostgreSQL database in Amazon RDS

### Console navigation

1. In the AWS Console search bar, type **RDS**.
2. Click **Aurora and RDS** (not Database Migration Service).
3. Check the upper-right region: **Sydney (`ap-southeast-2`)**.
4. In the left navigation, click **Databases** → **Create database**.
5. The console may initially offer **Aurora PostgreSQL Serverless / Express**. **We did not choose it.** We selected the **PostgreSQL elephant icon**, for a standard RDS PostgreSQL instance.
6. Under **Choose a database creation method**, choose **Easy create**.

### Values to select

| Console field | Value we selected | Why |
|---|---|---|
| Database engine | **PostgreSQL** | Compatible with the database already used by our application |
| DB instance size | **Free tier — `db.t4g.micro`** | Small, lower-cost instance (usage may still consume credits) |
| DB instance identifier | `it-support-db` | Name of the AWS database instance |
| Master username | `postgres` | PostgreSQL administrator login for this exercise |
| Credentials management | **Self managed** | We later stored the connection string in Secrets Manager |
| Password | **Your own strong private password** | Needed to authenticate to PostgreSQL |
| Set up EC2 connection | **Skip** | We have not deployed EC2 or ECS yet |

**Important:** "Free tier" on the creation screen does **not** mean a forever-free RDS server. Our account uses limited AWS credits. At creation time, the page displayed approximately **$0.029/hour** for the selected instance. Always check current pricing.

### Inspect the defaults before creating

Click **View default settings for Easy create**. Our screen showed:

| Setting | Value |
|---|---|
| VPC | Default VPC, `vpc-03633350c824b7e8b` (specific to our account) |
| Multi-AZ | No |
| Publicly accessible | **No** |
| Database port | **5432** |
| Encryption | Enabled |
| Automatic backups | Enabled |
| DB engine version | PostgreSQL **18.3** at creation time |
| DB security group | Default initially (we changed it later) |
| Delete protection | Not enabled |

**Why keep Publicly accessible = No?** Our application will connect privately inside the AWS VPC. The PostgreSQL port does not need to be exposed to the internet.

### Create and verify

1. Click **Create database**.
2. Go to **Aurora and RDS → Databases**.
3. Open **`it-support-db`** and wait for **Status: Available**.
4. Open **Connectivity & security**.
5. Find **Endpoint**, **Port (5432)**, **VPC** and **VPC security groups**.

**What is the endpoint?** It is the DNS address of the RDS database server, **not** a website. You will eventually put it in the application's connection URL. Keep passwords private.

---

## 2. Create a security group for our future ECS application

### Console navigation

1. Search **VPC** in the AWS Console → open **VPC**.
2. Click **Security groups** (under Security in the left navigation).
3. Click **Create security group**.
4. Enter:

| Field | Value |
|---|---|
| Security group name | `it-support-ecs-sg` |
| Description | `Security group for IT Support Agent ECS tasks` |
| VPC | The **same VPC** shown on RDS (`vpc-03633350c824b7e8b` in our account) |
| Inbound rules | **No rules yet** |
| Outbound rules | Default outbound allow-all (for the initial exercise) |

5. Click **Create security group**.

**Why?** A security group is a network firewall. This one identifies our future ECS container's network interfaces. We will allow **only members of this group** to reach the database on PostgreSQL port 5432. This security group **doesn't start ECS**.

---

## 3. Create a security group for RDS and allow ECS access

### Create the RDS security group

1. Stay in **VPC → Security groups** → click **Create security group**.
2. Enter:

| Field | Value |
|---|---|
| Security group name | `it-support-rds-sg` |
| Description | `PostgreSQL access for IT Support Agent` |
| VPC | Same VPC as RDS and ECS |

3. Under **Inbound rules**, click **Add rule** and select:

| Rule setting | Value |
|---|---|
| Type | **PostgreSQL** |
| Protocol | TCP |
| Port | **5432** |
| Source | **Custom → Security group `it-support-ecs-sg`** (select its SG ID from the dropdown) |

4. Keep default outbound rules; click **Create security group**.

**Why source = a security group rather than `0.0.0.0/0`?** It restricts database network access to AWS resources assigned to `it-support-ecs-sg`, instead of allowing connections from arbitrary internet addresses. A successful network connection will **still require a valid PostgreSQL username/password**.

### Attach the new security group to RDS

1. Search **RDS** → **Aurora and RDS → Databases**.
2. Select **`it-support-db`** → **Modify**.
3. Under **Connectivity**, find **VPC security groups**.
4. Select **`it-support-rds-sg`** and remove **`default`** from the selected security groups.
5. Continue → select **Apply immediately** → confirm the modification.
6. Return to the database's **Connectivity & security** tab and verify `it-support-rds-sg` is attached. Wait until any modifying status clears.

**High-level picture:**

```text
ECS task (later) with it-support-ecs-sg
          |
          | TCP 5432 permitted
          v
RDS with it-support-rds-sg
          |
          | username + password checked by PostgreSQL
          v
Database login
```

**Checkpoint:** Security groups permit the *future* ECS-to-RDS connection. They do not prove a connection has been made yet.

---

## 4. Store the database connection string in AWS Secrets Manager

### Why this step?

Our Python application reads:

```python
session_service = DatabaseSessionService(db_url=os.environ["DATABASE_URL"])
```

We must supply the `DATABASE_URL` environment variable **when the container starts**, without baking the password into the Docker image or committing it to GitHub. Secrets Manager stores the sensitive value; later ECS can fetch it via an IAM **task execution role** and inject it into the container.

### Console navigation

1. Search **Secrets Manager** in the AWS Console → open **AWS Secrets Manager**.
2. Confirm region **Sydney (`ap-southeast-2`)**.
3. Click **Store a new secret**.
4. For **Secret type**, choose **Other type of secret**.
5. Switch to **Plaintext**, rather than Key/value.
6. If you see **View as JSON**, turn it **off** and remove any example `{}` so the value is only **one plain string**.
7. Use this **template**, substituting your actual values privately:

```text
postgresql+asyncpg://USERNAME:URL_ENCODED_PASSWORD@RDS_ENDPOINT:5432/postgres
```

For our exercise, username was `postgres`, database name was `postgres`, and endpoint came from **RDS → Connectivity & security**. The **instance identifier** `it-support-db` is not automatically the SQL database name.

**Password safety:** If your password contains URL-special characters (`@`, `:`, `/`, `#`, `%`, etc.), percent-encode them in the URL. If any real password was posted in a chat, code snippet, or screenshot, **rotate it in RDS** and update the secret. Never include the real URL in documentation or git.

### Save the secret

8. For encryption, keep the default AWS-managed key: **`aws/secretsmanager`**.
9. Click **Next** → **Secret name:** `it-support/database-url`.
10. Leave automatic rotation **off** for this learning exercise; continue → **Store**.
11. Back in the **Secrets** list, confirm the secret exists; open its details and note the **Secret ARN** (not the secret value).

**What is completed here?** The secret is stored. **ECS injection is not configured yet**; this will happen when we create the task definition and its execution role permissions.

**Cost:** Secrets Manager charges for storing secrets and API calls, subject to applicable offers/credits. A single secret typically has a small recurring charge. Verify current pricing in the AWS console.

---

## 5. Pause costs when away (we discussed this but did not confirm it was done)

**What keeps consuming credits?**

| Resource | Idle / recurring charge? |
|---|---|
| **RDS PostgreSQL `it-support-db`** | **Yes** while running, including compute; storage and certain other charges can continue when stopped |
| Secrets Manager secret | Typically a small recurring storage fee |
| ECR image `v1` | Stored image consumes registry storage; free allowance/credits may apply |
| CodeBuild | A manual finished build does not keep consuming build minutes |
| Security groups and IAM role/policies | No standalone per-group or per-role charge |
| Empty ECS cluster | No Fargate task compute charge until tasks run |

### Temporarily stop RDS to save compute charges

1. Search **RDS** → **Aurora and RDS → Databases**.
2. Select **`it-support-db`**.
3. Click **Actions → Stop temporarily** and confirm.
4. Wait for the status **Stopped**.

**What is preserved?** The RDS instance configuration, database storage/data, endpoint and security-group associations. Storage/backups may still cost money. A standard stoppable RDS instance generally auto-restarts after **7 consecutive days**, so stopping it is **not an indefinite pause**.

### Start it again

1. Go to **RDS → Databases → `it-support-db`**.
2. Click **Actions → Start**.
3. Wait until its status returns to **Available** before trying to connect the app.

**Status note:** We recommended stopping RDS before the break, but the conversation did **not** confirm that its status became `Stopped`. Verify the actual status in the console.

---

## 6. Where we stopped, and what comes next

### Completed/confirmed in our walkthrough

- [x] ECR private repository contains Docker image **`it-support-agent-api:v1`**.
- [x] Standard RDS PostgreSQL instance **`it-support-db`** was created and reached **Available**.
- [x] Security group **`it-support-ecs-sg`** was created.
- [x] Security group **`it-support-rds-sg`** was created with TCP 5432 ingress from **`it-support-ecs-sg`**.
- [x] `it-support-rds-sg` was attached to RDS.
- [ ] Verify the secret **`it-support/database-url`** is present in Secrets Manager (the guide was followed; final save wasn't independently inspected).
- [ ] Verify whether RDS was temporarily **Stopped**.

### Not done yet

- [ ] Create ECS cluster, task definition and (later) service.
- [ ] Configure image `v1`, container port `8000` and runtime environment.
- [ ] Configure ECS **task execution role** permissions to read the database secret.
- [ ] Configure networking/subnets and avoid unintended NAT Gateway or public IP costs.
- [ ] Start ECS task and confirm it can access RDS.
- [ ] Authenticate the API before exposing a public endpoint; then test `/docs` and `/chat`.
- [ ] Check monitoring, credits and cleanup plan.

**Mental model:** ECR stores the application package; ECS/Fargate will run the package; RDS stores persistent ADK sessions; the VPC/security groups permit network traffic; Secrets Manager stores a credential; IAM decides whether ECS may retrieve it.

---

*Guide reflects our actual Nov 2026 walkthrough. Console layouts, pricing and eligibility can change. It is an instructional record, not a claim that unfinished resources have been deployed.*
