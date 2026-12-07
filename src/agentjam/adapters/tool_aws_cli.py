"""Fixed read-only CloudWatch aggregate query. No shell or caller-controlled arguments."""
import json
from agentjam.adapters.process_env import minimal_process_environment
from pathlib import Path
import subprocess
from agentjam.modules.tools.public import ToolFailure, ToolDescriptor
from agentjam.modules.tools.identity import IntegrationIdentity

class MockAlarmTool:
    id = "mock.alarm-count"
    descriptor = ToolDescriptor(id,"alarm-count",True,True)
    def collect(self):
        return 0

class AwsAlarmTool:
    id = "aws.cloudwatch.alarm-count"
    descriptor = ToolDescriptor(id,"alarm-count",False,True)
    def __init__(self, executable: Path, profile: str, region: str):
        self.executable, self.profile, self.region = executable, profile, region

    def verify(self):
        args=[str(self.executable),"sts","get-caller-identity","--profile",self.profile,
              "--region",self.region,"--output","json","--no-cli-pager","--no-cli-auto-prompt",
              "--cli-connect-timeout","5","--cli-read-timeout","10"]
        env=minimal_process_environment()
        env.update(AWS_PAGER="",AWS_IGNORE_CONFIGURED_ENDPOINT_URLS="true",AWS_EC2_METADATA_DISABLED="true")
        try:
            result=subprocess.run(args,shell=False,capture_output=True,timeout=30,env=env,check=False)
            if result.returncode or len(result.stdout)>4096:
                raise ValueError()
            data=json.loads(result.stdout)
            account,arn=data["Account"],data["Arn"]
            if not isinstance(account,str) or not isinstance(arn,str):
                raise ValueError()
            return IntegrationIdentity(account,arn,self.region)
        except (OSError,subprocess.TimeoutExpired,ValueError,TypeError,KeyError):
            raise ToolFailure("identity_unavailable") from None

    def collect(self):
        args = [str(self.executable), "cloudwatch", "describe-alarms",
                "--state-value", "ALARM", "--alarm-types", "CompositeAlarm", "MetricAlarm",
                "--profile", self.profile, "--region", self.region,
                "--query", "{metric:length(MetricAlarms),composite:length(CompositeAlarms)}",
                "--output", "json", "--no-cli-pager", "--no-cli-auto-prompt",
                "--cli-connect-timeout", "5", "--cli-read-timeout", "10"]
        # Do not pass explicit access keys or alternate AWS endpoint configuration.
        env = minimal_process_environment()
        env["AWS_PAGER"] = ""
        env["AWS_IGNORE_CONFIGURED_ENDPOINT_URLS"] = "true"
        env["AWS_EC2_METADATA_DISABLED"] = "true"
        try:
            result = subprocess.run(args, shell=False, capture_output=True, timeout=30,
                                    env=env, check=False)
        except subprocess.TimeoutExpired:
            raise ToolFailure("timeout") from None
        except OSError:
            raise ToolFailure("cli_unavailable") from None
        if result.returncode != 0:
            # No raw stderr; do not infer authentication state from every failure.
            raise ToolFailure("aws_query_failed_check_session_or_permissions")
        if len(result.stdout) > 4096:
            raise ToolFailure("invalid_result")
        try:
            data = json.loads(result.stdout)
            values = [data["metric"], data["composite"]]
            if any(type(v) is not int or v < 0 for v in values):
                raise ValueError()
            return sum(values)
        except (ValueError, TypeError, KeyError):
            raise ToolFailure("invalid_result") from None
