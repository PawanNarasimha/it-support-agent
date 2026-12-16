# AWS Hands-On Setup Guide: Free Account → GitHub → CodeBuild → ECR

**Example project:** Google ADK IT Support Agent (FastAPI + PostgreSQL)   
**Result:** Docker image `it-support-agent-api:v1` successfully built by AWS CodeBuild and stored in a private Amazon ECR repository.

> **Purpose:** A repeatable **AWS Console walkthrough** for someone starting from a new AWS account. It records both *where to click* and *why we did it*, including the GitHub App connection, the CodeBuild project sections, IAM permissions, `buildspec.yml`, and verification. Names and region are examples; replace them consistently for another project.
>
> **Scope:** This guide ends when an image is visible in ECR. It **does not** deploy a running API to AWS. ECS or another container runtime, PostgreSQL, secrets, and networking are separate next stages.

## Architecture: what we're building, in one glance

```text
Developer changes code and pushes it to GitHub
                         |
                         | AWS CodeConnections / GitHub App
                         | (allows AWS to read the repository)
                         v
                 AWS CodeBuild project
                 it-support-agent-build
                         |
                         | Reads buildspec.yml
                         | Runs docker build using Dockerfile
                         | Uses IAM service role to authenticate and push
                         v
               Amazon ECR private repository
                   it-support-agent-api
                         |
                         v
                   Image tag: v1

LATER, NOT COVERED HERE:
  ECS (or other compute) pulls image from ECR and runs FastAPI
  FastAPI reads secrets and connects to PostgreSQL
```

**Keep the four responsibilities separate:**

| Component | Job | What it is **not** |
|---|---|---|
| GitHub | Stores source code, `Dockerfile`, and `buildspec.yml` | A running server for the app |
| AWS CodeConnections (GitHub App) | Authorizes AWS to retrieve GitHub source | Permission to push images into ECR |
| AWS CodeBuild | Temporarily builds and uploads the Docker image | Permanent application hosting |
| Amazon ECR | Stores the built container image | A service that runs containers |

---

## 0. Before opening AWS: prepare the source repository

1. Ensure the application is in a **GitHub repository** that you own or have permission to access.
2. Confirm the repository includes a working `Dockerfile` and `requirements.txt` (or your app's dependency file), at the paths expected by the build.
3. Confirm `.gitignore` excludes `.env`, credentials, `*.db`, and other local secrets. Confirm `.dockerignore` excludes `.env`, `.git`, local databases, caches, and unnecessary files. **Do not commit secrets.**
4. Eventually add `buildspec.yml` to the repository root (full file in **Step 7**) before the first build.

For our project, `Dockerfile`, `requirements.txt`, and `buildspec.yml` were in the project root. We also had a `compose.yaml` for *local* FastAPI + PostgreSQL, but CodeBuild did not use Docker Compose to build the cloud image.

**Why:** CodeBuild starts in a fresh AWS build environment. It cannot read files that exist only on your laptop; it downloads the repository content from GitHub.

---

## 1. Create the AWS account and verify the Free plan

**In a browser:**

1. Search for **AWS Free Tier** or open <https://aws.amazon.com/free/>.
2. Choose **Create a free account**.
3. Enter your own genuine account information, address, contact phone number, and an authorized payment method as required for verification.
4. Complete account verification and sign in to the AWS Console.
5. If shown a plan choice, select **Free plan** for this exercise; do not upgrade to a paid plan merely to unlock IAM features.
6. In the AWS account/home dashboard, find the Free-plan summary and record the **plan**, **credits remaining**, and **days/expiration**.

**What we saw on our account (historical example, not a universal promise):**

- Plan: **Free**
- Credits initially shown: **$100** (despite advertising of **up to** $200)
- Days remaining at signup: **182**
- Free-plan expiration shown: **May 14, 2027**

**Why:** AWS resources belong to an account, and usage is metered there. Seeing credits in your own account is more reliable than assuming every advertised benefit applies to you. The Free plan has time, credit, and service-access limits. Pricing and account offers can change; check the **Billing and Cost Management** console and current AWS terms before creating further resources.

**Checkpoint:** You can open AWS Console and see your current Free-plan credit balance.

---

## 2. Choose one AWS Region and stick to it

1. In the AWS Console, look at the **Region selector** in the top navigation bar (some account/console views may show it differently).
2. Choose the Region in which you want to create the repository and build project.
3. For this walkthrough, select **Asia Pacific (Sydney) — `ap-southeast-2`**.

**Why:** Many AWS resources are regional. A repository created in Sydney is a separate resource from one in Mumbai. Using one Region avoids “repository not found” and incorrect endpoint problems.

**Checkpoint:** Any regional console page you open shows `ap-southeast-2`.

---

## 3. Create the destination: Amazon ECR private repository

**Console path:** In the AWS Console top search bar, type **ECR** → open **Elastic Container Registry** → **Private registry / Repositories** (or **Private repositories**) → **Create repository**.

Choose the following:

| Field / section | Choose for this example | Why |
|---|---|---|
| Repository visibility | **Private** | The application image should not be publicly downloadable by default. |
| Repository name | `it-support-agent-api` | A recognizable destination for the built image. |
| Image tag mutability | **Mutable** | Makes initial experiments simple; the tag `v1` can be overwritten if reused. |
| Encryption configuration | **AES-256** | Standard encryption at rest without needing a separately managed KMS key. |
| Image scanning | **Basic scanning** if offered; **scan on push is optional** | Checks for known vulnerabilities. Do not enable paid enhanced/Inspector scanning just for this exercise. |
| Other options | Leave defaults unless your organization has specific policies | Keeps first setup straightforward. |

Click **Create repository**.

**After creation:** Open the repository details and note the **Repository URI**. Its pattern is:

```text
<aws-account-id>.dkr.ecr.ap-southeast-2.amazonaws.com/it-support-agent-api
```

This is an **image registry address**, not an HTTP endpoint for FastAPI. Initially there will be **no image tags** because nothing has been pushed yet.

**Why we created ECR first:** We need a target repository where CodeBuild can upload the finished Docker image. Creating the repository is like making an empty storage location before filling it.

**Checkpoint:** A private ECR repository named `it-support-agent-api` exists in Sydney.

---

## 4. Choose how AWS will build the image

There were three possibilities:

1. **Local AWS CLI:** Build on the laptop and use AWS CLI + Docker to push directly to ECR. We skipped this because AWS CLI was not installed locally.
2. **GitHub Actions:** Build on GitHub's runner and authenticate to AWS using an IAM OIDC provider. We tried to configure it, but this account showed **IAM → Identity providers: “Feature unavailable.”** We did **not** bypass the restriction.
3. **AWS CodeBuild (chosen):** AWS downloads the GitHub repository, executes our `buildspec.yml`, builds Docker, and pushes to ECR.

**Why CodeBuild:** It avoids configuring AWS credentials/CLI on Windows, introduces the idea of a build service, and can run **manually** instead of on every Git push.

**Cost control:** A Git push by itself does not start an AWS CodeBuild job when webhooks are disabled. **Each manually started build may consume usage/credits**, while ECR image storage also remains a metered resource. Avoid starting repeated builds unnecessarily.

---

## 5. Connect GitHub to AWS with a GitHub App

We need to authorize CodeBuild to **read the GitHub repository**. This is separate from allowing CodeBuild to **write to ECR**.

### 5A. Open the connection setup

**Console path:** Search **CodeBuild** → open **AWS CodeBuild** → **Build projects** → **Create build project** → go to the **Source** section → select **GitHub** as source provider.

When prompted for credentials:

1. Choose **Default source credential** (the path we followed).
2. Click **Manage default source credential** if the account has no usable GitHub credential yet.
3. Under **Credential type**, select **GitHub App**.
4. Ignore **Personal access token** and **OAuth app** for this exercise; those are alternative authentication methods.
5. Under **Connection**, click **create a new GitHub connection**.

### 5B. Authorize the AWS GitHub App

This opens **Developer Tools → Connections → Create connection**.

1. Enter a **connection name**, for example `it-support-github`. **This field is a label, not your GitHub profile URL.**
2. For **App Installation**, choose **Install a new app**, unless you already have the correct AWS GitHub App installation available.
3. GitHub opens. Sign into the intended GitHub account and authorize the AWS app.
4. Where offered, choose **Only select repositories**, and grant access to your IT Support Agent repository rather than all repositories.
5. Return to AWS, select the app installation, and click **Connect**.
6. Open **Developer Tools → Connections** (search **Connections** or **CodeConnections** in the console if needed) and check that its **status is Available**.
7. Return to **CodeBuild → Manage default source credential**, select the **Available** GitHub App connection, and click **Save**.

**Why:** GitHub won't hand private code to AWS without permission. The GitHub App connection lets CodeBuild get source code *when it starts a build*. It does **not** mean a build runs after every GitHub push.

**Checkpoint:** There is an **Available** GitHub connection and CodeBuild can select the intended repository.

---

## 6. Create the AWS CodeBuild build project (all main Console sections)

**Console path:** AWS top search → **CodeBuild** → **Build projects** → **Create build project**.

Use these choices for our reproducible **manual Docker-to-ECR** build. AWS may slightly rename or reorder controls in its console.

### 6A. Project configuration

| Setting | What to select |
|---|---|
| Project name | **`it-support-agent-build`** |
| Description | Optional, e.g. `Manual Docker build and ECR push for IT Support Agent` |
| Build badge, extra tags, concurrent build settings | Leave defaults for this exercise |

**Why:** This is a saved configuration describing *what CodeBuild should build*. Creating the project doesn't itself build or deploy the app.

### 6B. Source

| Setting | What to select |
|---|---|
| Source provider | **GitHub** |
| Credentials | **Default source credential** → **GitHub App** connection from Step 5 |
| Repository | **Repository in my GitHub account** / choose the actual project repository |
| Source version | Use the branch containing `Dockerfile` and `buildspec.yml` (typically your default branch). If blank is supported, CodeBuild normally uses the repository default. |
| **Primary source webhook events** | **Disable / uncheck** “Rebuild every time a code change is pushed to this repository” |
| Additional Git options | Keep defaults unless your repository uses submodules or another special layout |

**Why:** CodeBuild needs to know *where code comes from*. Disabling the webhook makes this a **manual build**, protecting against unexpected build runs on every commit.

### 6C. Environment

| Setting | What to select | Why |
|---|---|---|
| Provisioning model | **On-demand** | Start a build machine only for a requested job. |
| Environment image | **Managed image** | Use an AWS-provided build environment rather than maintaining a custom build machine image. |
| Operating system | **Ubuntu** | Linux environment with standard build tooling. |
| Runtime(s) | **Standard** | Standard CodeBuild build image. |
| Image | **Latest supported Ubuntu standard image** offered in your Region | Provides build tools and Docker support. |
| Compute | **Smallest suitable Linux compute option** | Reduce build usage; increase only if the Docker build fails from insufficient resources. |
| Privileged mode | **Enabled** (often under **Additional configuration → Privileged**) | Required for the Docker-in-CodeBuild approach used here. |
| Service role | **New service role** | Give this job a temporary AWS identity; don't use root credentials. |
| Service role name | Leave generated name or use **`codebuild-it-support-agent-build-service-role`** | The role will receive ECR permissions in Step 8. |
| VPC, environment variables, certificates | Leave defaults / not configured for this build | No VPC connectivity or runtime API secrets were needed to package the image. |

**Important:** The CodeBuild *build-environment image* (Ubuntu/Standard) is **not** the same as the *application's Docker image* produced from the `Dockerfile`.

**Why privileged mode:** Our `buildspec.yml` invokes `docker build`, and the build environment must be able to access a Docker daemon. Keep elevated privileges limited to build projects that really require them.

### 6D. Buildspec

| Setting | What to select |
|---|---|
| Build specifications | **Use a buildspec file** |
| Buildspec name/path | **`buildspec.yml`** at the GitHub repository root |
| Insert build commands | **Do not use** for this guide |

**Why:** Build instructions live beside the code, are version-controlled and are easy for future contributors to reproduce. The complete file is shown in Step 7.

### 6E. Batch configuration, artifacts, logs

| Section | What to select | Why |
|---|---|---|
| Batch configuration | **Disabled** | We need one build, not a matrix or batch of builds. |
| Artifacts | **No artifacts** | Output is a Docker image pushed directly into ECR, not a ZIP uploaded to S3. |
| Logs | **CloudWatch Logs enabled**; leave normal/default log group settings | Lets us inspect each command and troubleshoot failures. |
| Other advanced options | Defaults unless your account requires changes | Avoid unrelated infrastructure. |

Click **Create build project**. **Do not start the build yet.** We must first make sure the service role is allowed to upload to ECR.

**Checkpoint:** A CodeBuild project called `it-support-agent-build` is visible in **Build projects** and its source points to the correct GitHub repo.

---

## 7. Create and commit the `buildspec.yml` file

**In your GitHub project (or local checkout):** Create `buildspec.yml` in the same directory as `Dockerfile`, commit it, and push it to the branch selected in CodeBuild.

For this project, the working build commands were:

```yaml
version: 0.2

phases:
  pre_build:
    commands:
      - echo "Logging in to Amazon ECR"
      - ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
      - REGISTRY="$ACCOUNT_ID.dkr.ecr.$AWS_DEFAULT_REGION.amazonaws.com"
      - IMAGE_URI="$REGISTRY/it-support-agent-api"
      - aws ecr get-login-password --region "$AWS_DEFAULT_REGION" | docker login --username AWS --password-stdin "$REGISTRY"

  build:
    commands:
      - echo "Building Docker image"
      - docker build -t "$IMAGE_URI:v1" .

  post_build:
    commands:
      - echo "Pushing Docker image to ECR"
      - docker push "$IMAGE_URI:v1"
```

**How the build works:**

1. `pre_build`: Uses temporary AWS credentials from the CodeBuild service role to discover the account ID and authenticate Docker with ECR.
2. `build`: Reads `Dockerfile` and packages the app and dependencies into an image tagged `v1`.
3. `post_build`: Uploads that image to ECR.

The AWS environment automatically supplies `AWS_DEFAULT_REGION`; `aws sts get-caller-identity` discovers the account ID, so the file doesn't need a hardcoded account number or permanent AWS keys.

**Distinguish three files:**

| File | Purpose |
|---|---|
| `Dockerfile` | **How** to turn the FastAPI/ADK application into a container image. |
| `buildspec.yml` | **When a CodeBuild run starts**, which shell commands build/push the image. |
| `compose.yaml` | How to run multiple containers **locally**; it isn't used by this CodeBuild command. |

**Important for future releases:** We used `v1` to prove the pipeline works. Prefer unique version or Git-commit tags for later deployments rather than overwriting `v1`. Also, **do not inject database passwords or model API keys at Docker build time**; the running service will receive its secrets at deployment time.

**Checkpoint:** The actual GitHub branch used by CodeBuild shows `Dockerfile`, `requirements.txt`, and `buildspec.yml`.

---

## 8. Authorize CodeBuild to push images to ECR (IAM visual editor)

### 8A. Find the CodeBuild service role

**Console path:** Search **CodeBuild** → **Build projects** → open `it-support-agent-build` → find **Environment / Service role** in project details → click the role name.

Or search **IAM** → **Roles** → search for:

```text
codebuild-it-support-agent-build-service-role
```

Open **Permissions**. In our original setup the role initially had **two policies**:

- `CodeBuildBasePolicy-...` — logging / build reporting permissions.
- `CodeBuildCodeConnectionsSourceCredentialsPolicy-...` — access to the GitHub connection.

Neither granted ECR upload rights. We added a third policy: **`ITSupportECRPushPolicy`**.

### 8B. Create ECR permissions visually (no JSON required)

**Route matching our observed result:** On the role **Permissions** page choose **Add permissions → Create inline policy**, then select the **Visual** editor if available. The resulting policy in our screenshot was shown as **Customer inline**, named `ITSupportECRPushPolicy`.

If that screen doesn't offer a visual editor, use this alternative supported route:

**IAM → Policies → Create policy → Visual**. After creating the customer-managed policy, return to the role → **Add permissions → Attach policies**, search by name, and attach it. The **permission rules** below are the same; only the policy's lifecycle differs.

In the **Visual editor**, configure **two permission blocks**:

**Block 1: Permission to upload to our repository**

1. **Select a service:** Search **Elastic Container Registry** / **ECR**.
2. **Actions allowed:** Select these **six** actions (use the actions search field):
   - `BatchCheckLayerAvailability`
   - `InitiateLayerUpload`
   - `UploadLayerPart`
   - `CompleteLayerUpload`
   - `PutImage`
   - `BatchGetImage`
3. **Effect:** **Allow**.
4. **Resources:** Select **Specific** and add the repository ARN. For a repeat setup, use:

   ```text
   arn:aws:ecr:<region>:<account-id>:repository/<repository-name>
   ```

   For this walkthrough the region is `ap-southeast-2` and the repository name is `it-support-agent-api`. You can find the exact ARN under **ECR → repository details**.

**Block 2: Permission to authenticate with ECR**

1. Click **Add more permissions** / **Add another permission block**.
2. Choose **Elastic Container Registry** again.
3. Select only `GetAuthorizationToken`.
4. **Effect:** **Allow**.
5. **Resources:** **All (`*`)** — required for this particular ECR action.

Choose **Next**, review the rules, and save the policy with name `ITSupportECRPushPolicy`. If you created a customer-managed policy through **IAM → Policies**, **attach it to the CodeBuild role** afterward.

**Do not grant** `AdministratorAccess` or all ECR actions on all repositories just to make the build work.

### 8C. Check the result

Return to the role → **Permissions** and expand the ECR policy. Verify:

- All six image upload actions are **Allow**, scoped to **`it-support-agent-api`**.
- `ecr:GetAuthorizationToken` is **Allow**, with resource `*`.
- The policy is actually **on the CodeBuild role**, not just created somewhere in IAM.

**Why:** AWS separates authentication and authorization. The CodeBuild **role** is who makes the call; the **policy** specifies what calls it can make; the **resource** limits which ECR repository receives images. The GitHub connection's permissions alone do not let it write to ECR.

**Checkpoint:** The CodeBuild role has ECR push permissions in addition to its two original policies.

---

## 9. Start the build manually (one time)

Before spending compute usage, verify:

- [ ] The repository is in the chosen AWS Region (`ap-southeast-2`).
- [ ] The latest GitHub branch contains `Dockerfile` and `buildspec.yml` at the expected paths.
- [ ] CodeBuild **Source** points to the right GitHub repository/branch.
- [ ] The **GitHub App connection** is Available.
- [ ] **Primary source webhook events** are disabled (no automatic builds on pushes).
- [ ] **Environment → Privileged mode** is enabled.
- [ ] **Buildspec** is set to **Use a buildspec file**, `buildspec.yml`.
- [ ] The **CodeBuild IAM service role** has ECR image push + authorization-token permissions.

**Console path:** Search **CodeBuild** → **Build projects** → select `it-support-agent-build` → **Start build** → **Start build**.

Then open the build execution and inspect **Phase details** / **Build logs**.

Expected phase progression:

| Phase | What it means |
|---|---|
| `SUBMITTED` / `QUEUED` / `PROVISIONING` | AWS receives the request and prepares a temporary build machine. |
| `DOWNLOAD_SOURCE` | CodeBuild downloads the GitHub repository using the app connection. |
| `INSTALL` | Prepares any build-image/runtime install phase (may be nearly instantaneous). |
| `PRE_BUILD` | Authenticates to the ECR registry. |
| `BUILD` | Executes `docker build`. |
| `POST_BUILD` | Executes `docker push`. |
| `UPLOAD_ARTIFACTS` / `FINALIZING` / `COMPLETED` | Finishes the job and records the result. No separate S3 artifact was configured. |

**Our real outcome on November 14, 2026:** All phases showed **Succeeded**, with `BUILD` taking approximately **45 seconds** and `POST_BUILD` approximately **17 seconds**. Timing will differ with image size, caching, Region, and build compute.

**Checkpoint:** Overall build status **Succeeded**, not just the `BUILD` phase. A failure in `POST_BUILD` could mean the Docker image was built but never uploaded.

---

## 10. Verify the pushed image in Amazon ECR

**Console path:** AWS top search → **ECR** → **Elastic Container Registry** → **Private repositories** → open **`it-support-agent-api`** → **Images**.

Confirm:

- **Image tag:** `v1`
- **Image digest:** present (a unique content identifier)
- **Pushed at:** near the successful build time
- **Repository:** `it-support-agent-api` in `ap-southeast-2`

**Our actual result:** `v1` appeared after the successful manual CodeBuild run. This establishes that **GitHub → CodeBuild → ECR** worked end to end.

The full image reference follows this pattern:

```text
<aws-account-id>.dkr.ecr.ap-southeast-2.amazonaws.com/it-support-agent-api:v1
```

**Why it matters:** A future service (e.g. ECS) can pull this exact image and create a **running container**. ECR currently stores it; it is **not a deployed FastAPI service** and has no `/docs` endpoint by itself.

---

## 11. Common obstacles from this exact setup

| Symptom | What we learned / where to look |
|---|---|
| AWS IAM **Identity providers** says “Feature unavailable” | Our Free-plan/new account UI restricted that path. We used **CodeBuild + GitHub App**, without upgrading. |
| GitHub authentication presents **GitHub App / Personal access token / OAuth app** | Select **GitHub App**. The others are alternative authentication mechanisms; you do not need them for this guide. |
| GitHub connection form asks for **Connection name** | Enter a label, e.g. `it-support-github`, **not** a profile URL. |
| Two connections have the same name | Go to **Developer Tools → Connections**; check **Available** status and the **ARN / installation / repository access**. The role's connection policy can show which ARN is used. |
| CodeBuild role shows two policies but no ECR permissions | Expand the policies or inspect their details. Add a narrowly scoped ECR upload policy using the IAM Visual editor. |
| `AccessDeniedException`, `ecr:PutImage`, or `ecr:GetAuthorizationToken` failure | Check the ECR policy is attached to the **CodeBuild service role**, its Region, repository ARN, and token permission. |
| `Cannot connect to the Docker daemon` | Check **CodeBuild → project → Edit → Environment → Additional configuration → Privileged**. |
| `buildspec.yml not found` | Verify the file is in the GitHub **source root/selected branch** and CodeBuild **Buildspec** uses the correct path. |
| GitHub commits keep starting new builds | Disable **Primary source webhook events** in **Edit → Source**. |
| Build succeeds but ECR has no `v1` | Check the `POST_BUILD` logs, AWS Region, repository name, and image tag. |

### Why our IAM policy was an *inline* policy

The actual successful screenshot showed `ITSupportECRPushPolicy` as **Customer inline** on the CodeBuild service role. The visual editor can also create a **customer-managed** policy, which is reusable across roles. Both are legitimate; the underlying permissions are what matter. For a one-project role, an inline policy is understandable. For an organization with reusable policies, a customer-managed policy may be preferable.

---

## 12. After success: what to keep, what not to do yet

**Keep:**

- AWS region recorded in your project documentation.
- `Dockerfile`, `buildspec.yml`, and `.dockerignore` in version control.
- The named CodeBuild project with **manual** triggering.
- The minimal ECR push policy and GitHub App connection.
- Image `v1` in ECR as proof the build worked.

**Don't assume:**

- That seeing `v1` in ECR means FastAPI is online.
- That GitHub pushes rebuild automatically (our webhook is disabled).
- That Docker build-time variables are the right way to pass production secrets.
- That the initial AWS credits make every service permanently free.

**Future release sequence:** Make a code change → push to GitHub → manually **Start build** → verify a **new image tag** in ECR → update the deployment runtime to use that tag. For real release automation, consider immutable tags or commit-SHA tags, CI tests and protected branches.

**Next infrastructure stage, separate from this guide:** Choose a Free-plan-eligible runtime and estimate costs; configure IAM to pull the image; provide credentials securely (e.g. through a secrets service); connect PostgreSQL; expose and protect the API endpoint; configure logs and monitoring.

---

## Quick replay checklist (for another project)

- [ ] Sign up, verify AWS Free-plan status and credits.
- [ ] Choose one Region and use it consistently.
- [ ] **Search ECR** → create a private repository.
- [ ] Put source, `Dockerfile`, `.dockerignore`, and `buildspec.yml` in GitHub.
- [ ] **Search CodeBuild** → create build project → Source: GitHub.
- [ ] **Manage default source credential** → GitHub App → create/choose an **Available** CodeConnections connection → select repository.
- [ ] Disable **Primary source webhook events**.
- [ ] Environment: **On-demand / Managed / Ubuntu / Standard / small Linux compute / Privileged enabled / New service role**.
- [ ] Buildspec: **Use a buildspec file** → `buildspec.yml`.
- [ ] Batch: off; Artifacts: none; CloudWatch Logs: on; Create project.
- [ ] **Search IAM → Roles** → CodeBuild service role → **Add permissions** → Visual ECR policy with scoped upload actions + `GetAuthorizationToken`.
- [ ] **CodeBuild → Start build** (manually) → verify all phases succeed.
- [ ] **ECR → repository → Images** → confirm the requested tag appears.

---

## AWS documentation references

These are reference material, not replacements for the console steps above:

- [AWS Free Tier](https://aws.amazon.com/free/)
- [Create an ECR private repository](https://docs.aws.amazon.com/AmazonECR/latest/userguide/repository-create.html)
- [ECR basic image scanning](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-scanning-basic-enabling.html)
- [Create a CodeBuild project (Console)](https://docs.aws.amazon.com/codebuild/latest/userguide/create-project.html)
- [CodeBuild GitHub App connections](https://docs.aws.amazon.com/codebuild/latest/userguide/connections-github-app.html)
- [CodeBuild Docker image → ECR sample](https://docs.aws.amazon.com/codebuild/latest/userguide/sample-docker.html)
- [CodeBuild buildspec reference](https://docs.aws.amazon.com/codebuild/latest/userguide/build-spec-ref.html)
- [IAM policy Visual editor](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_create-console.html)
- [CodeBuild privileged mode troubleshooting](https://docs.aws.amazon.com/codebuild/latest/userguide/troubleshooting.html)

**End state:** Code packaged and published as `it-support-agent-api:v1` in Amazon ECR. Runtime deployment is the next separate milestone.
