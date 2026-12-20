"""开发环境启动入口。"""

from __future__ import annotations

import os

from scs import create_app

app = create_app()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("SCS_HOST", "127.0.0.1"),
        port=int(os.environ.get("SCS_PORT", "5000")),
        debug=os.environ.get("SCS_DEBUG") == "1",
    )
