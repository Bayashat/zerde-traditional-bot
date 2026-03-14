from __future__ import annotations

import os
from typing import Any

from aws_cdk import CfnOutput, Duration, Stack
from aws_cdk import aws_autoscaling as autoscaling
from aws_cdk import aws_certificatemanager as acm
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_ecr_assets as ecr_assets
from aws_cdk import aws_elasticloadbalancingv2 as elbv2
from aws_cdk import aws_iam as iam
from aws_cdk import aws_rds as rds
from aws_cdk import aws_ssm as ssm
from constructs import Construct


class ZerdeTraditionalBotStack(Stack):
    """EC2 + ALB + RDS infrastructure for Zerde Traditional Bot."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        db_username: str = "zerdebotuser",
        db_name: str = "zerdebot",
        env_name: str = "dev",
        **kwargs: Any,
    ) -> None:
        """
        :param db_username: Database master username.
        :param db_name: Initial database name.
        """
        super().__init__(scope, construct_id, **kwargs)

        project_name_prefix = f"ZerdeTraditional{env_name.capitalize()}"
        stack_name_prefix = f"zerde-traditional-{env_name}"

        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

        # bot_token_param = ssm.StringParameter(
        #     self,
        #     f"{project_name_prefix}TokenParameter",
        #     parameter_name="/zerde/bot/token",
        #     string_value="REPLACE_ME_IN_CONSOLE",
        # )
        bot_token_param = ssm.StringParameter.from_secure_string_parameter_attributes(
            self, f"{project_name_prefix}TokenParameter", parameter_name="/zerde/bot/token"
        )
        # webhook_secret_param = ssm.StringParameter(
        #     self,
        #     f"{project_name_prefix}WebhookSecretParameter",
        #     parameter_name="/zerde/bot/webhook_secret",
        #     string_value="REPLACE_ME_IN_CONSOLE",
        # )
        webhook_secret_param = ssm.StringParameter.from_secure_string_parameter_attributes(
            self, f"{project_name_prefix}WebhookSecretParameter", parameter_name="/zerde/bot/webhook_secret"
        )

        # VPC: 2 AZs, public + isolated DB subnets, NO NAT (cost-optimized).
        vpc = ec2.Vpc(
            self,
            f"{project_name_prefix}Vpc",
            vpc_name=f"{stack_name_prefix}-vpc",
            max_azs=2,
            nat_gateways=0,
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24,
                ),
                ec2.SubnetConfiguration(
                    name="Db",
                    subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
                    cidr_mask=28,
                ),
            ],
        )

        # Security groups
        alb_sg = ec2.SecurityGroup(
            self,
            f"{project_name_prefix}AlbSecurityGroup",
            security_group_name=f"{stack_name_prefix}-alb-sg",
            vpc=vpc,
            description="ALB SG: allows HTTP/HTTPS from the internet",
            allow_all_outbound=True,
        )
        alb_sg.add_ingress_rule(
            peer=ec2.Peer.any_ipv4(),
            connection=ec2.Port.tcp(80),
            description="Allow HTTP from anywhere",
        )
        alb_sg.add_ingress_rule(
            peer=ec2.Peer.any_ipv4(),
            connection=ec2.Port.tcp(443),
            description="Allow HTTPS from anywhere",
        )

        ec2_sg = ec2.SecurityGroup(
            self,
            f"{project_name_prefix}Ec2AppSecurityGroup",
            security_group_name=f"{stack_name_prefix}-ec2-sg",
            vpc=vpc,
            description="App SG: only accepts traffic from ALB on 8000",
            allow_all_outbound=True,
        )
        ec2_sg.add_ingress_rule(
            peer=alb_sg,
            connection=ec2.Port.tcp(8000),
            description="Allow HTTP from ALB only",
        )

        db_sg = ec2.SecurityGroup(
            self,
            f"{project_name_prefix}DbSecurityGroup",
            security_group_name=f"{stack_name_prefix}-db-sg",
            vpc=vpc,
            description="DB SG: only accepts Postgres from app instances",
            allow_all_outbound=True,
        )
        db_sg.add_ingress_rule(
            peer=ec2_sg,
            connection=ec2.Port.tcp(5432),
            description="Allow Postgres from app instances only",
        )

        # RDS PostgreSQL in isolated subnets
        db_instance = rds.DatabaseInstance(
            self,
            f"{project_name_prefix}Postgres",
            engine=rds.DatabaseInstanceEngine.postgres(
                version=rds.PostgresEngineVersion.VER_16,
            ),
            instance_type=ec2.InstanceType.of(
                ec2.InstanceClass.T4G,
                ec2.InstanceSize.MICRO,
            ),
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
            ),
            security_groups=[db_sg],
            database_name=db_name,
            credentials=rds.Credentials.from_generated_secret(db_username),
            multi_az=False,
            allocated_storage=20,
            max_allocated_storage=50,
            deletion_protection=False,
            backup_retention=Duration.days(1),
            publicly_accessible=False,
        )

        if db_instance.secret is None:
            msg = "RDS secret was not generated; credentials are required for EC2 bootstrap."
            raise ValueError(msg)
        db_secret_arn = db_instance.secret.secret_arn

        # Instance role
        instance_role = iam.Role(
            self,
            f"{project_name_prefix}InstanceRole",
            role_name=f"{stack_name_prefix}-instance-role",
            assumed_by=iam.ServicePrincipal("ec2.amazonaws.com"),
        )
        instance_role.add_managed_policy(
            iam.ManagedPolicy.from_aws_managed_policy_name(
                "CloudWatchAgentServerPolicy",
            ),
        )
        instance_role.add_managed_policy(
            iam.ManagedPolicy.from_aws_managed_policy_name(
                "AmazonSSMManagedInstanceCore",
            ),
        )

        app_image = ecr_assets.DockerImageAsset(
            self,
            "ZerdeBotImage",
            directory=base_dir,
            file="Dockerfile",
            platform=ecr_assets.Platform.LINUX_ARM64,
            exclude=[
                "infra/cdk.out",
                "infra/cdk.out/**",
                ".venv",
                ".venv/**",
                "__pycache__",
                "**/__pycache__",
            ],
        )
        app_image.repository.grant_pull(instance_role)

        bot_token_param.grant_read(instance_role)
        webhook_secret_param.grant_read(instance_role)
        db_instance.secret.grant_read(instance_role)

        # UserData: install Docker, pull image, run container on 8000.
        user_data = ec2.UserData.for_linux()
        user_data.add_commands(
            "set -xe",
            "yum update -y",
            "yum install -y docker awscli jq",
            "systemctl enable docker",
            "systemctl start docker",
            "usermod -aG docker ec2-user || true",
            f"AWS_REGION={self.region}",
            # Static resource identifiers from CDK-generated resources
            f'BOT_TOKEN_PARAM_NAME="{bot_token_param.parameter_name}"',
            f'WEBHOOK_SECRET_PARAM_NAME="{webhook_secret_param.parameter_name}"',
            f'DB_SECRET_ARN="{db_secret_arn}"',
            # Resolve secrets from SSM and Secrets Manager
            'BOT_TOKEN=$(aws ssm get-parameter --name "$BOT_TOKEN_PARAM_NAME" '
            "--with-decryption --query 'Parameter.Value' --output text)",
            'WEBHOOK_SECRET=$(aws ssm get-parameter --name "$WEBHOOK_SECRET_PARAM_NAME" '
            "--with-decryption --query 'Parameter.Value' --output text)",
            'DB_SECRET_JSON=$(aws secretsmanager get-secret-value --secret-id "$DB_SECRET_ARN" '
            "--query 'SecretString' --output text)",
            'DB_USERNAME=$(echo "$DB_SECRET_JSON" | jq -r ".username")',
            'DB_PASSWORD=$(echo "$DB_SECRET_JSON" | jq -r ".password")',
            'DB_HOST=$(echo "$DB_SECRET_JSON" | jq -r ".host")',
            'DB_PORT=$(echo "$DB_SECRET_JSON" | jq -r ".port // 5432")',
            f'DB_NAME_FROM_SECRET=$(echo "$DB_SECRET_JSON" | jq -r \'.dbname // "{db_name}"\')',
            "export BOT_TOKEN WEBHOOK_SECRET",
            'DATABASE_URL="postgresql+asyncpg://${DB_USERNAME}:${DB_PASSWORD}@${DB_HOST}:${DB_PORT}/${DB_NAME_FROM_SECRET}"',  # noqa: E501
            "export DATABASE_URL",
            # Login to ECR (domain extracted from repository URI)
            'ECR_DOMAIN=$(echo "{image_uri}" | cut -d"/" -f1)'.format(
                image_uri=app_image.image_uri,
            ),
            'aws ecr get-login-password --region "$AWS_REGION" | '
            'docker login --username AWS --password-stdin "$ECR_DOMAIN"',
            f"docker pull {app_image.image_uri}",
            "docker stop zerde-bot || true",
            "docker rm zerde-bot || true",
            "docker run --rm "
            "-e DATABASE_URL=$DATABASE_URL "
            f"{app_image.image_uri} python scripts/run_migrations.py",
            "docker run -d --name zerde-bot "
            "-p 8000:8000 "
            "--restart unless-stopped "
            "-e BOT_TOKEN=$BOT_TOKEN "
            "-e WEBHOOK_SECRET=$WEBHOOK_SECRET "
            "-e DATABASE_URL=$DATABASE_URL "
            f"{app_image.image_uri}",
        )

        # Launch Template
        launch_template = ec2.LaunchTemplate(
            self,
            f"{project_name_prefix}LaunchTemplate",
            launch_template_name=f"{stack_name_prefix}-lt",
            machine_image=ec2.MachineImage.latest_amazon_linux2023(
                cpu_type=ec2.AmazonLinuxCpuType.ARM_64,
            ),
            instance_type=ec2.InstanceType.of(
                ec2.InstanceClass.T4G,
                ec2.InstanceSize.MICRO,
            ),
            security_group=ec2_sg,
            role=instance_role,
            user_data=user_data,
            require_imdsv2=True,
        )

        # Auto Scaling Group
        asg = autoscaling.AutoScalingGroup(
            self,
            f"{project_name_prefix}Asg",
            auto_scaling_group_name=f"{stack_name_prefix}-asg",
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
            min_capacity=1,
            max_capacity=1,
            desired_capacity=1,
            launch_template=launch_template,
        )

        # Application Load Balancer
        alb = elbv2.ApplicationLoadBalancer(
            self,
            f"{project_name_prefix}Alb",
            load_balancer_name=f"{stack_name_prefix}-alb",
            vpc=vpc,
            internet_facing=True,
            security_group=alb_sg,
        )

        ssl_cert_arn = "arn:aws:acm:eu-central-1:469511944682:certificate/dd606ed4-1f7d-463e-abd8-c690257594da"
        certificate = acm.Certificate.from_certificate_arn(self, f"{project_name_prefix}Certificate", ssl_cert_arn)

        https_listener = alb.add_listener(
            f"{project_name_prefix}HttpsListener",
            port=443,
            certificates=[certificate],
            open=True,
        )

        https_listener.add_targets(
            f"{project_name_prefix}Targets",
            target_group_name=f"{stack_name_prefix}-tg",
            port=8000,
            targets=[asg],
            health_check=elbv2.HealthCheck(
                path="/health",
                healthy_http_codes="200",
                interval=Duration.seconds(30),
                healthy_threshold_count=2,
            ),
        )

        alb.add_listener(
            f"{project_name_prefix}HttpListener",
            port=80,
            open=True,
            default_action=elbv2.ListenerAction.redirect(
                port="443",
                protocol="HTTPS",
                permanent=True,
            ),
        )

        # Outputs
        CfnOutput(self, f"{project_name_prefix}AlbDnsName", value=alb.load_balancer_dns_name)
        CfnOutput(self, f"{project_name_prefix}DbEndpoint", value=db_instance.instance_endpoint.hostname)
        CfnOutput(self, f"{project_name_prefix}AsgName", value=asg.auto_scaling_group_name)
        CfnOutput(self, f"{project_name_prefix}ImageUri", value=app_image.image_uri)
        CfnOutput(self, f"{project_name_prefix}BotTokenParameterName", value=bot_token_param.parameter_name)
        CfnOutput(self, f"{project_name_prefix}WebhookSecretParameterName", value=webhook_secret_param.parameter_name)
