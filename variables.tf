variable "name_prefix" {
  description = <<-EOT
    Optional disambiguator inserted into all role names (admin, github, state-manager).
    Set this when two environments share an AWS account — most commonly when multiple
    environments write their state-manager role to the same tfstates account. Leave empty
    for the single-environment-per-account default; existing role names are preserved.
    Positioned left of repo_name so it survives truncation to IAM's 64-char limit.
  EOT
  type        = string
  default     = ""

  validation {
    condition     = var.name_prefix == "" || can(regex("^[a-z0-9_-]+$", var.name_prefix))
    error_message = <<-EOT
      name_prefix must be empty or contain only lowercase letters, numbers,
      hyphens, and underscores. Got: ${var.name_prefix}
    EOT
  }
}

variable "environment" {
  description = "Environment name (e.g., development, staging, production)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9_]+$", var.environment))
    error_message = <<-EOT
      environment must contain only lowercase letters, numbers, and underscores.
      Got: ${var.environment}
    EOT
  }
}

variable "allowed_arns" {
  description = <<-EOT
    A list of ARNs `ih-tf-{var.repo_name}-github` is allowed to assume
    besides `ih-tf-{var.repo_name}-admin` and `ih-tf-{var.repo_name}-state-manager` roles.
  EOT
  type        = list(string)
  default     = []
}

variable "allow_assume_all_roles" {
  description = "If true the -github role may assume all possible roles."
  type        = bool
  default     = false
}

variable "admin_policy_name" {
  description = "Name of the IAM policy the `ih-tf-{var.repo_name}-admin` role will have. This is what the role can do."
  type        = string
  default     = "AdministratorAccess"
}

variable "trusted_arns" {
  description = <<-EOT
    A list of ARNs besides `ih-tf-{var.repo_name}-github` that are allowed to assume
    the `ih-tf-{var.repo_name}-admin` and `ih-tf-{var.repo_name}-state-manager` role.
  EOT
  type        = list(string)
  default     = []
}

variable "trusted_arn_patterns" {
  description = <<-EOT
    ARN patterns (with wildcards) for roles allowed to assume the admin and state-manager roles.
    Uses StringLike condition on aws:PrincipalArn instead of exact matching.
    Useful for AWS SSO roles with auto-generated suffixes that change when permission sets are recreated.
    Each pattern must include an explicit 12-digit AWS account ID.
  EOT
  type        = list(string)
  default     = []

  validation {
    condition = alltrue([
      for p in var.trusted_arn_patterns :
      can(regex("^arn:aws:iam::[0-9]{12}:(role|user|assumed-role)/[^*]+", p))
    ])
    error_message = <<-EOT
      Each trusted_arn_patterns entry must be of the form
      'arn:aws:iam::<account_id>:(role|user|assumed-role)/<path>' with at least one non-wildcard
      character in the resource path. Account-wide patterns like ':*' or ':role/*' are not allowed.
      Got: ${jsonencode(var.trusted_arn_patterns)}
    EOT
  }
}

variable "gh_org_name" {
  description = "GitHub organization name."
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z0-9-]+$", var.gh_org_name))
    error_message = "gh_org_name must contain only letters, numbers, and hyphens. Got: ${var.gh_org_name}"
  }
}

variable "gh_org_id" {
  description = <<-EOT
    Numeric ID of the GitHub organization, e.g. `121984263` for `infrahouse`: `gh api orgs/<gh_org_name> --jq .id`.
    Passed to the github-role module, which pins it in the immutable subject pattern of the GitHub role's trust.
    Leave it `null` to keep the organization ID a wildcard, as earlier releases did. A wildcard ID also matches "/", "@"
    and ":", so set both gh_org_id and gh_repo_id for a repository that gets GitHub's immutable subject.
  EOT
  type        = string
  default     = null

  validation {
    condition     = var.gh_org_id == null ? true : can(regex("^[1-9][0-9]*$", var.gh_org_id))
    error_message = <<-EOT
      gh_org_id must be the numeric ID of the organization, not its name. Find it with
      "gh api orgs/<gh_org_name> --jq .id", or leave gh_org_id null. Got: ${jsonencode(var.gh_org_id)}
    EOT
  }
}

variable "gh_repo_id" {
  description = <<-EOT
    Numeric ID of the repository: `gh api repos/<gh_org_name>/<repo_name> --jq .id`. Requires gh_org_id.
    Passed to the github-role module, which pins it in the immutable subject pattern of the GitHub role's trust.
    Leave it `null` to keep the repository ID a wildcard, as earlier releases did.
  EOT
  type        = string
  default     = null

  validation {
    condition     = var.gh_repo_id == null ? true : can(regex("^[1-9][0-9]*$", var.gh_repo_id))
    error_message = <<-EOT
      gh_repo_id must be the numeric ID of the repository, not its name. Find it with
      "gh api repos/<gh_org_name>/<repo_name> --jq .id", or leave gh_repo_id null. Got: ${jsonencode(var.gh_repo_id)}
    EOT
  }
}

variable "max_session_duration" {
  description = "Maximum session duration (in seconds) that you want to set for the specified role."
  type        = number
  default     = 12 * 3600

  validation {
    condition     = var.max_session_duration >= 900 && var.max_session_duration <= 43200
    error_message = "max_session_duration must be between 900 and 43200 seconds. Got: ${var.max_session_duration}"
  }
}

variable "repo_name" {
  description = "Repository name in GitHub. Without the organization part."
  type        = string
}

variable "state_key" {
  description = <<-EOT
    Path to the Terraform state object inside var.state_bucket (matches the backend "key" argument).
    The state-manager IAM policy is scoped to this path, so the value MUST match the backend config.
  EOT
  type        = string
  default     = "terraform.tfstate"

  validation {
    condition     = can(regex("^[a-zA-Z0-9/_.-]+$", var.state_key))
    error_message = <<-EOT
      state_key must contain only alphanumeric characters, slashes, underscores, dots, and hyphens.
      Got: ${var.state_key}
    EOT
  }
}

variable "state_bucket" {
  description = "Name of the S3 bucket with the state"
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", var.state_bucket))
    error_message = "state_bucket must be a valid S3 bucket name (3-63 chars, lowercase, numbers, hyphens, dots). Got: ${var.state_bucket}"
  }
}

variable "terraform_locks_table_arn" {
  description = "DynamoDB table that holds Terraform state locks."
  type        = string

  validation {
    condition     = can(regex("^arn:aws:dynamodb:[a-z0-9-]+:[0-9]{12}:table/.+$", var.terraform_locks_table_arn))
    error_message = "terraform_locks_table_arn must be a valid DynamoDB table ARN. Got: ${var.terraform_locks_table_arn}"
  }
}
