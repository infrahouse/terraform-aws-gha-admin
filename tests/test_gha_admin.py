import json
import sys
from os import path as osp
from subprocess import CalledProcessError, run
from typing import List, Optional

import pytest
from botocore.client import BaseClient
from pytest_infrahouse import terraform_apply

from tests.conftest import (
    TRACE_TERRAFORM,
    TEST_ACCOUNT,
    LOG,
    TERRAFORM_ROOT_DIR,
    assert_github_trust,
    update_terraform_tf,
    cleanup_dot_terraform,
    write_gha_module,
)

# The last release that created the GitHub role itself instead of through the github-role module.
PREVIOUS_RELEASE = "4.1.0"
REGISTRY_SOURCE = "registry.infrahouse.com/infrahouse/gha-admin/aws"
# Where Terraform says a check ran: this module's validation rules, or github-role's precondition.
THIS_MODULE_VALIDATION = "This was checked by the validation rule at ../../variables.tf"
GITHUB_ROLE_PRECONDITION = "on .terraform/modules/gha.github_role/data_sources.tf"


@pytest.mark.parametrize(
    "aws_provider_version",
    ["~> 6.0"],
    ids=["aws-6"],
)
def test_gha_admin(
    ec2_client_map,
    iam_client,
    aws_provider_version,
):
    terraform_module_dir = osp.join(TERRAFORM_ROOT_DIR, "gha-admin")
    cleanup_dot_terraform(terraform_module_dir)
    update_terraform_tf(terraform_module_dir, aws_provider_version)
    try:
        with terraform_apply(
            terraform_module_dir,
            json_output=True,
            var_file="terraform.tfvars",
            enable_trace=TRACE_TERRAFORM,
        ) as tf_out:
            assert (
                tf_out["admin_role_arn"]["value"]
                == f"arn:aws:iam::{TEST_ACCOUNT}:role/ih-tf-foo-repo-admin"
            )
            assert (
                tf_out["github_role_arn"]["value"]
                == f"arn:aws:iam::{TEST_ACCOUNT}:role/ih-tf-foo-repo-github"
            )
            assert (
                tf_out["state_manager_role_arn"]["value"]
                == f"arn:aws:iam::{TEST_ACCOUNT}:role/ih-tf-foo-repo-state-manager"
            )
            assert_github_trust(
                iam_client, "ih-tf-foo-repo-github", "foo-org", "foo-repo"
            )
    except CalledProcessError as err:
        LOG.error(err)
        LOG.info("STDOUT: %s", err.stdout)
        LOG.error("STDERR: %s", err.stderr)
        if TRACE_TERRAFORM:
            LOG.info("Check output in files tf-apply-trace.txt, tf-destroy-trace.txt.")
        sys.exit(1)


@pytest.mark.parametrize(
    "aws_provider_version",
    ["~> 6.0"],
    ids=["aws-6"],
)
def test_gha_admin_name_prefix(
    ec2_client_map,
    iam_client,
    aws_provider_version,
):
    terraform_module_dir = osp.join(TERRAFORM_ROOT_DIR, "gha-admin")
    cleanup_dot_terraform(terraform_module_dir)
    update_terraform_tf(terraform_module_dir, aws_provider_version)
    try:
        with terraform_apply(
            terraform_module_dir,
            json_output=True,
            var_file="terraform-prefix.tfvars",
            enable_trace=TRACE_TERRAFORM,
        ) as tf_out:
            assert (
                tf_out["admin_role_arn"]["value"]
                == f"arn:aws:iam::{TEST_ACCOUNT}:role/ih-tf-staging-foo-repo-admin"
            )
            assert (
                tf_out["github_role_arn"]["value"]
                == f"arn:aws:iam::{TEST_ACCOUNT}:role/ih-tf-staging-foo-repo-github"
            )
            assert (
                tf_out["state_manager_role_arn"]["value"]
                == f"arn:aws:iam::{TEST_ACCOUNT}:role/ih-tf-staging-foo-repo-state-manager"
            )
            assert_github_trust(
                iam_client, "ih-tf-staging-foo-repo-github", "foo-org", "foo-repo"
            )
    except CalledProcessError as err:
        LOG.error(err)
        LOG.info("STDOUT: %s", err.stdout)
        LOG.error("STDERR: %s", err.stderr)
        if TRACE_TERRAFORM:
            LOG.info("Check output in files tf-apply-trace.txt, tf-destroy-trace.txt.")
        sys.exit(1)


@pytest.mark.parametrize(
    "aws_provider_version",
    ["~> 6.0"],
    ids=["aws-6"],
)
def test_gha_admin_pinned_ids(
    iam_client: BaseClient,
    aws_provider_version: str,
) -> None:
    """
    With gh_org_id and gh_repo_id set, the GitHub role's immutable subject pattern
    pins both IDs instead of wildcards, and the legacy pattern stays as it is.

    :param iam_client: boto3 IAM client in the test account.
    :param aws_provider_version: Version constraint for the hashicorp/aws provider.
    """
    terraform_module_dir = osp.join(TERRAFORM_ROOT_DIR, "gha-admin")
    cleanup_dot_terraform(terraform_module_dir)
    update_terraform_tf(terraform_module_dir, aws_provider_version)
    try:
        with terraform_apply(
            terraform_module_dir,
            json_output=True,
            var_file="terraform-ids.tfvars",
            enable_trace=TRACE_TERRAFORM,
        ) as tf_out:
            assert (
                tf_out["github_role_arn"]["value"]
                == f"arn:aws:iam::{TEST_ACCOUNT}:role/ih-tf-foo-repo-github"
            )
            assert_github_trust(
                iam_client,
                "ih-tf-foo-repo-github",
                "foo-org",
                "foo-repo",
                gh_org_id="121984263",
                gh_repo_id="1491975477",
            )
    except CalledProcessError as err:
        LOG.error(err)
        LOG.info("STDOUT: %s", err.stdout)
        LOG.error("STDERR: %s", err.stderr)
        if TRACE_TERRAFORM:
            LOG.info("Check output in files tf-apply-trace.txt, tf-destroy-trace.txt.")
        raise


@pytest.fixture(scope="module")
def gha_admin_initialized() -> str:
    """
    Initialize the gha-admin test root module once, with hashicorp/aws ``~> 6.0``, for the
    plan-only cases of test_gha_admin_ids_rejected. They only plan, so they can share one
    ``terraform init``. No other test touches the directory while they run, one after another.

    :return: Path to the initialized test root module.
    """
    terraform_module_dir = osp.join(TERRAFORM_ROOT_DIR, "gha-admin")
    cleanup_dot_terraform(terraform_module_dir)
    update_terraform_tf(terraform_module_dir, "~> 6.0")
    try:
        run(
            ["terraform", "init", "-input=false", "-no-color"],
            cwd=terraform_module_dir,
            check=True,
            capture_output=True,
            text=True,
        )
    except CalledProcessError as err:
        LOG.error(err)
        LOG.info("STDOUT: %s", err.stdout)
        LOG.error("STDERR: %s", err.stderr)
        raise
    return terraform_module_dir


@pytest.mark.parametrize(
    "gh_org_id, gh_repo_id, expected_errors",
    [
        (
            "foo-org",
            None,
            [
                "gh_org_id must be the numeric ID of the organization, not its name.",
                THIS_MODULE_VALIDATION,
            ],
        ),
        (
            "121984263",
            "foo-repo",
            [
                "gh_repo_id must be the numeric ID of the repository, not its name.",
                THIS_MODULE_VALIDATION,
            ],
        ),
        (
            None,
            "1491975477",
            [
                "gh_repo_id is set but gh_org_id is not.",
                GITHUB_ROLE_PRECONDITION,
            ],
        ),
    ],
    ids=["org-name", "repo-name", "repo-without-org"],
)
def test_gha_admin_ids_rejected(
    gha_admin_initialized: str,
    gh_org_id: Optional[str],
    gh_repo_id: Optional[str],
    expected_errors: List[str],
) -> None:
    """
    A gh_org_id or gh_repo_id that isn't a numeric ID fails this module's validation, and a
    gh_repo_id without gh_org_id fails github-role's precondition. Either way the plan fails,
    so nothing is applied. github-role validates the IDs too, with the same message for
    gh_repo_id, so each case also checks where Terraform says the check ran.

    :param gha_admin_initialized: Path to the initialized test root module.
    :param gh_org_id: Value for the module's gh_org_id, or None to leave it null.
    :param gh_repo_id: Value for the module's gh_repo_id, or None to leave it null.
    :param expected_errors: Texts the plan's error output must contain.
    """
    id_vars = [
        f"-var={name}={value}"
        for name, value in [("gh_org_id", gh_org_id), ("gh_repo_id", gh_repo_id)]
        if value is not None
    ]
    plan = run(
        [
            "terraform",
            "plan",
            "-input=false",
            "-no-color",
            "-var-file=terraform.tfvars",
            *id_vars,
        ],
        cwd=gha_admin_initialized,
        capture_output=True,
        text=True,
    )
    LOG.info("STDOUT: %s", plan.stdout)
    LOG.info("STDERR: %s", plan.stderr)
    assert plan.returncode != 0
    # Terraform wraps diagnostic text, so compare with whitespace collapsed.
    errors = " ".join(plan.stderr.split())
    for expected_error in expected_errors:
        assert expected_error in errors


@pytest.mark.parametrize(
    "aws_provider_version",
    ["~> 6.0"],
    ids=["aws-6"],
)
def test_upgrade_keeps_github_role(
    ec2_client_map,
    iam_client,
    aws_provider_version: str,
) -> None:
    """
    Upgrading from the previous release moves the GitHub role into the github-role module
    and updates it in place: no resource is created or destroyed, and the role then trusts
    the immutable OIDC subject claim too.
    """
    terraform_module_dir = osp.join(TERRAFORM_ROOT_DIR, "gha-admin-upgrade")
    cleanup_dot_terraform(terraform_module_dir)
    update_terraform_tf(terraform_module_dir, aws_provider_version)
    write_gha_module(terraform_module_dir, REGISTRY_SOURCE, PREVIOUS_RELEASE)
    try:
        with terraform_apply(
            terraform_module_dir,
            json_output=True,
            var_file="terraform.tfvars",
            enable_trace=TRACE_TERRAFORM,
        ) as tf_out:
            role_name = tf_out["github_role_arn"]["value"].split("/")[-1]

            write_gha_module(terraform_module_dir, "./../../")
            plan = plan_upgrade(terraform_module_dir)
            changes = {
                change["address"]: change
                for change in plan["resource_changes"]
                if change["mode"] == "managed"
            }
            created_or_destroyed = [
                address
                for address, change in changes.items()
                if {"create", "delete"} & set(change["change"]["actions"])
            ]
            assert created_or_destroyed == []

            github_role = changes["module.gha.module.github_role.aws_iam_role.github"]
            assert github_role["previous_address"] == "module.gha.aws_iam_role.github"
            assert github_role["change"]["actions"] == ["update"]

            run(
                ["terraform", "apply", "-input=false", "-no-color", "upgrade.tfplan"],
                cwd=terraform_module_dir,
                check=True,
            )
            assert_github_trust(iam_client, role_name, "foo-org", "foo-upgrade")
    except CalledProcessError as err:
        LOG.error(err)
        LOG.info("STDOUT: %s", err.stdout)
        LOG.error("STDERR: %s", err.stderr)
        if TRACE_TERRAFORM:
            LOG.info("Check output in files tf-apply-trace.txt, tf-destroy-trace.txt.")
        sys.exit(1)


def plan_upgrade(terraform_module_dir: str) -> dict:
    """
    Re-initialize after the module source changed, save the plan to upgrade.tfplan
    and return it as JSON.

    :param terraform_module_dir: Directory of the test root module.
    :return: Output of ``terraform show -json`` for the saved plan.
    """
    for cmd in [
        ["terraform", "init", "-input=false", "-no-color"],
        [
            "terraform",
            "plan",
            "-var-file=terraform.tfvars",
            "-input=false",
            "-no-color",
            "-out=upgrade.tfplan",
        ],
    ]:
        run(cmd, cwd=terraform_module_dir, check=True)
    shown = run(
        ["terraform", "show", "-json", "upgrade.tfplan"],
        cwd=terraform_module_dir,
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(shown.stdout)
