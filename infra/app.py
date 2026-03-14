import os

from aws_cdk import App, Environment
from stack import ZerdeTraditionalBotStack

app = App()

env_name = app.node.try_get_context("env") or "dev"
env_config = Environment(
    account=os.getenv("CDK_DEFAULT_ACCOUNT"), region=os.getenv("CDK_DEFAULT_REGION", "eu-central-1")
)

if env_name not in ["dev", "prod"]:
    raise ValueError(f"Invalid environment: {env_name}. Must be 'dev' or 'prod'")


ZerdeTraditionalBotStack(
    app,
    f"ZerdeTraditionalBotStack-{env_name}",
    env_name=env_name,
    env=env_config,
    description=f"Zerde Traditional Bot Infrastructure Stack - {env_name}",
)

app.synth()
