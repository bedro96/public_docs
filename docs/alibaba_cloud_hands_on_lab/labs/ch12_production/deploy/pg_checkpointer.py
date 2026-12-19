"""Chapter 12 · deploy — signature only: a Postgres checkpointer for the service graph and a Key Vault key loader.

Neither runs in this lab (no Postgres, no Azure, and `langgraph-checkpoint-postgres` / `azure-keyvault-secrets` are not in
requirements.txt). The names follow the libraries' public documentation; check them against the versions you install.
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager


@asynccontextmanager
async def postgres_checkpointer():
    """Conversation state that survives a restart or a rolling deploy, shared by every replica (SqliteSaver is single-node)."""
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

    async with AsyncPostgresSaver.from_conn_string(os.environ["DATABASE_URL"]) as saver:
        await saver.setup()  # creates the tables; in production run it once from a migration job, not from every replica
        yield saver


def key_from_vault(vault_url: str, secret_name: str = "dashscope-api-key") -> str:
    """Fetch the key at start-up with the app's managed identity: nothing secret in the image, the compose file or the env file."""
    from azure.identity import DefaultAzureCredential
    from azure.keyvault.secrets import SecretClient

    return SecretClient(vault_url=vault_url, credential=DefaultAzureCredential()).get_secret(secret_name).value


# usage (signature):
#   async with postgres_checkpointer() as saver:
#       graph = builder.compile(checkpointer=saver)
#       await graph.ainvoke(state, config={"configurable": {"thread_id": user_id}})
