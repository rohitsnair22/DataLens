import multiprocessing
import os
import socket
import sys
import threading
from pathlib import Path


def main():
    multiprocessing.freeze_support()
    if sys.argv[1:2] == ["--ml-worker"]:
        from backend.app.services.ml_worker import run
        run(sys.argv[2])
        return
    token = os.environ.pop("DATALENS_SESSION", "")
    if len(token) < 40:
        sys.exit("Start this service from DataLens.")
    import uvicorn
    from fastapi.responses import JSONResponse
    from fastapi.staticfiles import StaticFiles
    import secrets
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        os.environ["DATALENS_API_PORT"] = str(port)
        from backend.app.main import app
        @app.middleware("http")
        async def authorize(request, call_next):
            if not secrets.compare_digest(request.headers.get("x-datalens-session","").encode(), token.encode()):
                return JSONResponse({"detail":"Private desktop session required."},status_code=403)
            response = await call_next(request)
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; worker-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
            return response
        app.mount("/", StaticFiles(directory=Path(sys._MEIPASS)/"frontend/dist",html=True))
        server = uvicorn.Server(uvicorn.Config(app,log_level="warning",access_log=False))
        def parent_watch():
            sys.stdin.buffer.read()
            server.should_exit = True
        threading.Thread(target=parent_watch,daemon=True).start()
        print(port,flush=True)
        server.run(sockets=[sock])


if __name__=="__main__":
    main()
