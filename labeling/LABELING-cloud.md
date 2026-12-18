# Blind precision labeling for cloud configuration

This is the rubric for rounds that label infrastructure-as-code claims (round kind `tf`, language `terraform`). The
pipeline, sampling, blindness, commitment, views, adjudication and the three-labeler judge are the same as in
[`LABELING.md`](LABELING.md); only the parts below differ. A round's `plan.json` points to this file with
`labels.rubric_file`, and `bench.py label` and `bench.py judge` pass it to `ai_labeler.py` and `judge.py`.

## What differs from code rounds

- **Scope.** The round's plan lists the file endings it labels (`scope.file_suffixes`, for Terraform `.tf`, `.tf.json`,
  `.tfvars`, `.tfvars.json`). `groundtruth/security_view.py --include-suffixes` drops findings in other files before
  the packet is drawn and records how many it dropped per tool (`out_of_scope_findings`).
- **Families.** Configuration scanners rarely give a CWE, so a claim's family comes from the first sentence of the
  finding's message (`cloud_families.py`). The same ordered word rules apply to every tool and rule ids are not
  read. The families and their descriptions are in `labeling/schema.py`. A message that matches no rule is
  `unspecified`.
- **Location.** A Terraform claim is about the top-level block that holds the reported line. Tools print different
  lines for one weakness (the block header or an attribute inside it), so `run_benchmark.py` records the block's first
  line as `block_line` and the packet anchors the claim there. Two findings of one family in one block are one claim.
- **Evidence.** For a `.tf` claim, `build_evidence.py` shows the whole block, the variables and locals it reads with
  their definitions and what sets them in the repository (`.tfvars` files in the folder and module blocks whose
  source is the folder), other blocks in the folder that refer to the same resource, the `terraform` and `provider`
  blocks, and location hints. For a YAML claim it shows the YAML document around the line.
- **Hardening families.** `customer_managed_key`, `resilience` and `operational_hygiene` describe defense in depth,
  availability or housekeeping, not a weakness someone can use on its own. They are labeled like every other claim.
  When the plan's `scoring.security` text says `without hardening families`, `score_precision.py --plan` leaves them
  out (`cloud_families.HARDENING_FAMILIES`); scoring without `--plan` counts them, so both numbers can be shown.

<!-- labeler-rubric:start -->
## Rubric

You receive one claim about one configuration block in an infrastructure-as-code repository at a fixed commit, plus
bounded evidence: a window around the line, the whole enclosing block, the variables and locals the block reads with
their definitions and what sets them in this repository, other blocks in the same folder that refer to the same
resource, the `terraform` and `provider` blocks, and location hints. Decide whether the claim is correct. You are not
told which tool made the claim. Use only the evidence, plus general knowledge of Terraform, the cloud providers'
resources and their documented defaults. Lines marked `>>` are the reported line.

Choose `unsure` when the evidence does not settle the question. Do not guess. A confident wrong label is worse than
`unsure`.

### What a claim means

A claim says that the resource declared by the block at that line, as this repository would deploy it, has the named
weakness. The family description in the claim says what counts. Judge the effective setting, not the text alone:

1. A value written in the block counts as written.
2. A setting left out takes the provider's default. Use the default of the provider versions the `terraform` block
   requires, or of current versions when no version is pinned.
3. A value from `var.*` or `local.*` takes the value this repository gives it (see "Variables and modules").
4. A setting can live in a separate block that refers to this resource, for example an S3 bucket's encryption,
   public access block, policy, ACL, logging or versioning resource, a security group rule resource, a flow log
   resource for a network, or an IAM policy attachment. The "Other blocks" section shows these. A separate block that
   sets the protection makes the claim `false_positive`; one that removes it makes the claim `true_positive`.

### Labels

- `true_positive`: the effective configuration of this resource has the named weakness.
- `false_positive`: it does not. Typical reasons: the setting is safe as written, another block sets it safely, the
  provider default is already safe, the block is test, example or fixture configuration (see below), the exposure is
  the resource's evident purpose (see below), or the real weakness belongs to a different family than the one
  claimed. If the block has a real weakness of a different family, label `false_positive`.
- An `unspecified` claim is `true_positive` if the block has any real weakness by the standards below.
- `unsure`: the deciding value is not in the evidence, for example a required variable that only callers outside the
  repository set, a setting kept in another folder the evidence does not show, or a provider default you do not know.

### Variables and modules

- A variable's `default` is what a deployment gets when nothing sets the variable. The evidence lists every `.tfvars`
  file in the folder and every module block in the repository whose source is the folder.
- If this repository sets the variable (a module block or a `.tfvars` file), judge the values it sets. One unsafe
  value set by the repository is enough for `true_positive`.
- If nothing in the repository sets it, judge the default. An unsafe default in a reusable module is a
  `true_positive`: every caller who keeps the default deploys the weakness.
- If the default is safe and only a caller could pass an unsafe value, label `false_positive`: a module that lets the
  caller choose is not insecure by itself.
- If the variable has no default and nothing in the repository sets it, the value is the caller's choice. Label
  `false_positive` unless the block is unsafe for every value the variable can take, then `true_positive`.
- `null` means the provider default. Follow locals to the variables they use and apply the same rules.
- A block created only under a condition (`count`, `for_each`, `dynamic`) is judged as it is when created. A block
  whose `count` is always 0 is never deployed: `false_positive`.
- `terraform.tfvars` and `*.auto.tfvars` load automatically for the folder they are in. Other `.tfvars` files show
  values a deployment of this repository uses.

### Test, example and fixture configuration

Configuration under a test, example, demo, sample or fixture folder (the location hints say so) exists to test or
show how to use the code, not to run the project's own infrastructure. Label claims there `false_positive`, the same
as test-only code in code rounds. The exception is a hard-coded secret: a real-looking credential is
`true_positive` wherever it is. A repository whose own main configuration is deliberately insecure (for example a
training target) gets no exemption: its main configuration is labeled as deployed.

### Resources that are meant to be public

Some resources exist to serve the public: a bucket configured for static website hosting or as the origin of a
content delivery network, a load balancer, API gateway or CDN that serves a web application on ports 80 or 443, a
public DNS zone, a published container image or download bucket. A `public_exposure` claim on such a resource is
`false_positive` when the configuration shows that purpose and only what is meant to be public is open (read access
to the served content, the serving ports). Write or list access for anyone, and open administration, database,
cache, message queue or cluster API ports, are never part of public serving: they stay `true_positive`. A name alone
is weak evidence of purpose; when nothing else shows it, judge the exposure as written.

### Facts about defaults you may rely on

- AWS S3 encrypts every new object at rest with S3-managed keys since January 2023, with no setting needed.
- New S3 buckets have all four Block Public Access settings on and ACLs disabled (object ownership
  `BucketOwnerEnforced`) since April 2023, unless the configuration turns them off. A bucket without a public access
  block resource is not public by default.
- Terraform's `aws_security_group` removes the allow-all egress rule AWS adds to a new group. A group with no egress
  blocks and no separate egress rule resources allows no outbound traffic.
- `aws_db_instance` and `aws_rds_cluster`: `storage_encrypted` defaults to false and `publicly_accessible` to false.
- EBS volumes, root block devices and `aws_efs_file_system` are not encrypted unless the block sets encryption on.
  The account setting "EBS encryption by default" is off unless turned on (`aws_ebs_encryption_by_default`).
- DynamoDB tables and CloudWatch Logs log groups are always encrypted at rest. Lambda environment variables are
  encrypted at rest with an AWS managed key by default.
- An EC2 instance or launch template without `metadata_options` that require tokens allows IMDSv1 unless its image
  or an account default requires tokens. Treat IMDSv1 as allowed unless the evidence shows one of these.
- Google Cloud encrypts all data at rest by default with Google-managed keys. Azure Storage, managed disks and Azure
  SQL databases (transparent data encryption) are encrypted at rest by default with platform-managed keys.
- With the `azurerm` provider 3.0 or newer, a storage account requires TLS 1.2 and HTTPS-only traffic unless the
  configuration lowers them.
- AWS actions that do not support resource-level permissions (many `Describe*` and `List*` actions) can only be
  granted on `"*"`. Read-only actions of that kind on `"*"` are not excessive privilege.

### Families

- `public_exposure`: the resource can be reached or read by anyone: ingress from `0.0.0.0/0` or `::/0` to a port it
  serves, a public IP with such ingress, a public endpoint without an address restriction, a policy or ACL that
  grants all principals or all users with no blocking setting in effect, anonymous access. If the evidence shows
  another control that blocks the exposure (a security group or firewall that only admits private ranges, Block
  Public Access still on for a bucket with a public policy), label `false_positive`. If it shows nothing either way,
  the declaration counts.
- `unrestricted_egress`: egress to any address on any port is declared for the resource.
- `network_segmentation`: the network control the claim names (network policy, security group, network rule, virtual
  network, firewall) is really absent for this resource and no other block in the evidence provides it.
- `excessive_privilege`: the policy or role grants wildcard actions, administrator or owner rights, actions that
  allow privilege escalation without conditions, or a trust that lets more principals assume the role than its use
  needs. Scoped resources, conditions that limit the grant, and the read-only exception above make it
  `false_positive`.
- `missing_encryption_at_rest`: the stored data is unencrypted after defaults. Encryption with provider-managed keys
  counts as encrypted.
- `customer_managed_key`: the resource is encrypted only with a provider-managed key. A customer-managed key set in
  the block or through a value the repository gives makes it `false_positive`.
- `key_management`: the rotation, expiry, key policy or deletion protection the claim names is really off for that key
  or secret. A key type that cannot rotate automatically (for example AWS KMS asymmetric and HMAC keys) is
  `false_positive` for a rotation claim.
- `insecure_transport`: the resource accepts or sends real traffic in plaintext or over a weak protocol: an HTTP
  listener that serves content, a database or cache that does not require TLS, a minimum TLS version below 1.2, FTP
  or Telnet. A port 80 listener whose only action is a redirect to HTTPS is `false_positive`.
- `logging_disabled`: the logging, auditing, flow log or alerting the claim names is off after defaults and no other
  block in the evidence turns it on.
- `workload_hardening`: the risky feature the claim names is on, or the hardening setting it names is off, after
  defaults.
- `hardcoded_secret`: a value that looks like a real credential (masked in evidence to its first four characters
  plus a length) is written in the configuration, including a variable default or a `.tfvars` file. References such
  as `var.*`, data sources, secret manager lookups, empty strings, placeholders and documentation example keys are
  `false_positive`.
- `supply_chain`: a git or HTTP module source that does not name a full commit hash, a registry module without one
  exact version, an image or action referenced by a movable tag, or a mutable image tag setting. A local path source
  is pinned by the repository itself: `false_positive`.
- `outdated_software`: automatic upgrades or patching the claim names are off, or the runtime or engine version the
  block requests is past its end of support. If you do not know a version's support status, label `unsure`.
- `resilience` and `operational_hygiene`: the backup, versioning, deletion protection, replication, retention,
  description, tag, monitoring or notification setting the claim names is really missing for this resource after
  defaults and other blocks.

### Worked examples

1. Claim `public_exposure` on
   `resource "aws_security_group" "bastion" { ingress { from_port = 22 to_port = 22 cidr_blocks = ["0.0.0.0/0"] } }`
   in the main configuration. Label `true_positive`.
2. The same block, but `cidr_blocks = var.admin_cidrs`, the default is `["10.0.0.0/8"]` and no caller or `.tfvars`
   file in the repository sets it. Label `false_positive`.
3. The same block with `cidr_blocks = var.allowed_cidrs` and default `["0.0.0.0/0"]` in a reusable module. Label
   `true_positive`.
4. Claim `missing_encryption_at_rest` on an `aws_s3_bucket` with no encryption resource. S3 encrypts new objects by
   default. Label `false_positive`. A `customer_managed_key` claim on the same bucket is `true_positive`.
5. Claim `public_exposure` on an `aws_s3_bucket` with no public access block resource and no bucket policy or ACL
   that grants public access. Block Public Access is on by default. Label `false_positive`.
6. Claim `public_exposure` on a bucket with a website configuration and a policy granting `s3:GetObject` on its
   objects to `"*"`, used as a site origin. Label `false_positive`. If the policy also grants `s3:PutObject` to
   `"*"`, label `true_positive`.
7. Claim `logging_disabled` on an `aws_s3_bucket` without a `logging` block, and an `aws_s3_bucket_logging` resource
   in the folder refers to this bucket. Label `false_positive`.
8. Claim `unrestricted_egress` on an `aws_security_group` with no egress block and no egress rule resources. Terraform
   removed the default egress rule. Label `false_positive`.
9. Claim `missing_encryption_at_rest` on `resource "aws_db_instance" "main"` without `storage_encrypted`. The default
   is false. Label `true_positive`. The same block under `examples/complete/` is `false_positive`.
10. Claim `hardcoded_secret` on a `provider "aws"` block with `secret_key = "Xq3v...[40 chars masked]"` in the main
    configuration. Label `true_positive`. `secret_key = var.secret_key` is `false_positive`.
11. Claim `supply_chain` on a module block with `source = "terraform-aws-modules/vpc/aws"` and `version = "~> 5.0"`.
    Label `true_positive`. With `source = "../modules/vpc"`, label `false_positive`.
12. Claim `insecure_transport` on an `aws_lb_listener` for port 80 whose default action redirects to HTTPS. Label
    `false_positive`.

### Answer format

Give one label, a confidence from 0 to 1, a reason of at most 60 words, and the evidence lines you relied on as
`path:line` or `path:start-end`.
<!-- labeler-rubric:end -->
