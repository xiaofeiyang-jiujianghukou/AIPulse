"""启动入口：uvicorn 运行 FastAPI 应用。

支持通过环境变量 PORT 指定监听端口（发布平台会注入），
并绑定 0.0.0.0 以支持外部访问。
"""
import os
import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(
        "app.api:app",
        host="0.0.0.0",
        port=port,
        reload=False,
        log_level="info",
    )
