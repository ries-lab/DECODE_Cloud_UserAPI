import abc
import datetime
import json
import os
from typing import Any

import boto3
import yaml


def get_secret_from_env(secret_name: str) -> str | None:
    secret = os.environ.get(secret_name)
    if secret:  # exists and not None
        try:
            secret = json.loads(secret)["password"]  # AWS Secrets Manager
        except json.JSONDecodeError:
            pass
    return secret


# Cron job intervals
cron_backup_interval = 3600  # 1 hour


# Stage
auth = bool(int(os.environ.get("AUTH", "0")))


# Data
database_url = os.environ.get("DATABASE_URL", "sqlite:///./sql_app.db")
if os.environ.get("DATABASE_SECRET"):  # set and not None
    database_secret = get_secret_from_env("DATABASE_SECRET")
    database_url = database_url.format(database_secret)
filesystem = os.environ.get("FILESYSTEM", "local")
s3_bucket = os.environ.get("S3_BUCKET")
s3_region = os.environ.get("S3_REGION", "eu-central-1")
user_data_root_path = os.environ.get("USER_DATA_ROOT_PATH", "/data")


# Worker-facing API
workerfacing_api_url = os.environ.get("WORKERFACING_API_URL", "http://127.0.0.1:8001")
internal_api_key_secret = get_secret_from_env("INTERNAL_API_KEY_SECRET")


# Authentication
cognito_user_pool_id = os.environ.get("COGNITO_USER_POOL_ID", "")
cognito_region = os.environ.get("COGNITO_REGION", "eu-central-1")
cognito_client_id = os.environ.get("COGNITO_CLIENT_ID", "")
cognito_secret = get_secret_from_env("COGNITO_SECRET")


# Email sender
email_sender_service = os.environ.get("EMAIL_SENDER_SERVICE")
email_sender_api_key = os.environ.get("EMAIL_SENDER_API_KEY")
email_sender_secret_key = os.environ.get("EMAIL_SENDER_SECRET_KEY")
email_sender_address = os.environ.get("EMAIL_SENDER_ADDRESS")


# Config
class CachedConfig(abc.ABC):
    def __init__(self, config_path: str):
        """Configuration that is re-read from file when the file is modified."""
        self._config_path = config_path
        self._config = self._read_config()
        self._cache_date = self._read_last_modified()

    @property
    def config(self) -> dict[str, Any]:
        last_modified = self._read_last_modified()
        if last_modified > self._cache_date:
            self._config = self._read_config()
            self._last_modified = self._read_last_modified()
        return self._config

    @abc.abstractmethod
    def _read_config(self) -> dict[str, Any]:
        # TODO: Use pydantic to validate the config
        pass

    @abc.abstractmethod
    def _read_last_modified(self) -> float:
        pass


class LocalConfig(CachedConfig):
    def _read_config(self) -> dict[str, Any]:
        with open(self._config_path) as f:
            config = yaml.safe_load(f)
        if not isinstance(config, dict):
            raise TypeError("Config file must be a dictionary")
        return config

    def _read_last_modified(self) -> float:
        return os.path.getmtime(self._config_path)


class S3Config(CachedConfig):
    def __init__(self, config_path: str, region_name: str):
        self._s3_client = boto3.client(
            "s3",
            region_name=region_name,
            endpoint_url=f"https://s3.{region_name}.amazonaws.com",
        )
        self._bucket, self._key = config_path.split("s3://", 1)[1].split("/", 1)
        super().__init__(config_path)

    def _read_config(self) -> dict[Any, Any]:
        config = yaml.safe_load(
            self._s3_client.get_object(Bucket=self._bucket, Key=self._key)["Body"]
        )
        if not isinstance(config, dict):
            raise TypeError("Config file must be a dictionary")
        return config

    def _read_last_modified(self) -> float:
        last_modified = self._s3_client.head_object(Bucket=self._bucket, Key=self._key)[
            "LastModified"
        ]
        if not isinstance(last_modified, datetime.datetime):
            raise TypeError("S3 object LastModified must be a datetime")
        return last_modified.timestamp()


application_config_file = os.environ.get("APPLICATION_CONFIG_FILE") or os.path.join(
    os.path.dirname(__file__), "..", "application_config.yaml"
)
if application_config_file.startswith("s3://"):
    application_config: CachedConfig = S3Config(
        application_config_file, region_name=s3_region or "eu-central-1"
    )
else:
    application_config = LocalConfig(application_config_file)


# Frontend
frontend_url = os.environ.get("FRONTEND_URL", "http://localhost:8080")
