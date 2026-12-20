"""Start SDGSIM Studio (Dash app) on http://127.0.0.1:8060.   python start_app.py [--port 8060]"""
import os
import runpy
import sys
import webbrowser
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "app"))
sys.path.insert(0, HERE)

if __name__ == "__main__":
    port = 8060
    if "--port" in sys.argv:
        port = int(sys.argv[sys.argv.index("--port") + 1])
    if "--no-browser" not in sys.argv:
        threading.Timer(2.5, lambda: webbrowser.open("http://127.0.0.1:%d" % port)).start()
    else:
        sys.argv.remove("--no-browser")
    sys.argv = [os.path.join(HERE, "app", "app.py")] + sys.argv[1:]
    runpy.run_path(sys.argv[0], run_name="__main__")
