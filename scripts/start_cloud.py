import uvicorn

from backend.app.core.deployment_config import load_settings


def main():
    settings = load_settings()

    if not settings.cloud_demo:
        raise RuntimeError(
            "Cloud entry point requires cloud-demo mode."
        )

    uvicorn.run(
        "backend.app.main:app",
        host="0.0.0.0",
        port=settings.port,
        workers=1,
        reload=False,
        proxy_headers=False,
        server_header=False,
        access_log=False,
        timeout_keep_alive=5,
    )


if __name__ == "__main__":
    main()
