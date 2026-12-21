# resolver.py
#
# Local stand-in for a PURL service (w3id.org), to try out content negotiation
# on a built site without deploying anything:
#
#   uv run main.py && uv run resolver.py
#   curl -sIH "Accept: text/turtle" http://localhost:8001/<path of an entity URI>
#
# Port 8001 plays w3id.org: it only redirects, with the same rules the build
# writes to <output_dir>/w3id.htaccess. Port 8000 plays the static host: it
# only serves the files in the output directory. The redirects go to it, not
# to [shards] site_url, which names the production host.

from functools import partial
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import unquote, urlsplit
from src.path_resolver import load_plan
from src.purl import MIME_TYPES, resolve
from src.settings import OUTPUT_DIR

STATIC_HOST = "http://localhost:8000/"


class PurlHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = unquote(urlsplit(self.path).path)  # what Apache matches its rules against
        target = resolve(path, self.headers.get("Accept", ""), self.headers.get("User-Agent", ""))
        if target is None:  # w3id.org would go on to its other rules
            self.send_error(404, "No format requested that the rules serve")
            return
        self.send_response(303)
        self.send_header("Location", STATIC_HOST + target)
        self.end_headers()

    do_HEAD = do_GET


class StaticHandler(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        **{f".{extension}": mime for extension, mime in MIME_TYPES.items()},
    }


if __name__ == "__main__":
    load_plan(OUTPUT_DIR)
    static = ThreadingHTTPServer(("localhost", 8000), partial(StaticHandler, directory=str(OUTPUT_DIR)))
    Thread(target=static.serve_forever, daemon=True).start()
    print(f"Static host:   {STATIC_HOST}  (serves {OUTPUT_DIR}/)")
    print("PURL resolver: http://localhost:8001/  (redirects entity URI paths)")
    ThreadingHTTPServer(("localhost", 8001), PurlHandler).serve_forever()
