"""Print Buffer GraphQL mutation names (to find the 'share now' mutation)."""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from buffer import ROOT, Buffer  # noqa: E402
from twitch import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, ".env"))
b = Buffer(os.environ.get("BUFFER_API_KEY"))
data = b.gql("""{ __schema { mutationType { fields { name args { name type { name kind ofType { name } } } } } } }""")
t = b.gql("""{ __type(name: "PublishPostNowInput") { inputFields { name type { name kind ofType { name } } } } }""")
print("PublishPostNowInput:", [(x["name"], x["type"]["name"] or x["type"]["ofType"]["name"])
                               for x in t["__type"]["inputFields"]])
for f in data["__schema"]["mutationType"]["fields"]:
    if any(w in f["name"].lower() for w in ("post", "share", "publish")):
        args = ", ".join(f"{a['name']}:{a['type']['name'] or a['type']['ofType']['name']}" for a in f["args"])
        print(f"{f['name']}({args})")
