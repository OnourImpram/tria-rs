#!/usr/bin/env python3
"""Authorized hosted retrieval of two exact old artifacts. Never print credentials or signed URLs."""
import hashlib,os,pathlib,sys,urllib.error,urllib.parse,urllib.request
if not __debug__:
    raise RuntimeError("strict assertions mandatory")
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None
opener=urllib.request.build_opener(NoRedirect)
API="https://api.github.com/repos/OnourImpram/tria-rs/"
def api_request(path):
    return urllib.request.Request(API+path,headers={"Accept":"application/vnd.github+json","Authorization":"Bearer "+os.environ["GH_TOKEN"],"X-GitHub-Api-Version":"2022-11-28","User-Agent":"tria-r86-immutable-old-replay"})
def get_metadata(path):
    with opener.open(api_request(path),timeout=60) as res:
        assert res.status==200
        b=res.read(2_000_001)
        assert len(b)<2_000_001
        return b
def get_archive(artifact,size,digest):
    try:
        with opener.open(api_request(f"actions/artifacts/{artifact}/zip"),timeout=60) as res:
            raise AssertionError("expected isolated artifact blob redirect")
    except urllib.error.HTTPError as exc:
        assert exc.code in (302,303)
        url=exc.headers["Location"]
    parts=urllib.parse.urlsplit(url)
    assert parts.scheme=="https" and parts.hostname and parts.hostname.endswith(".blob.core.windows.net") and not parts.username and not parts.password and not parts.fragment and parts.port in (None,443)
    # The authenticated request has ended. No auth or API headers accompany
    # the separately signed short-lived storage URL, and neither is logged.
    with opener.open(urllib.request.Request(url,headers={"User-Agent":"tria-r86-immutable-old-replay"}),timeout=120) as res:
        assert res.status==200
        b=res.read(size+1)
    assert len(b)==size and hashlib.sha256(b).hexdigest()==digest
    return b
def main():
    assert os.environ["GITHUB_REPOSITORY"]=="OnourImpram/tria-rs"
    assert os.environ.get("GITHUB_API_URL","https://api.github.com")=="https://api.github.com"
    assert os.environ["GH_TOKEN"]
    out=pathlib.Path(sys.argv[1]).resolve()
    out.mkdir(exist_ok=False)
    for path,name in (
        ("actions/runs/52294348168","run.json"),
        ("actions/jobs/161725611452","job.json"),
        ("actions/artifacts/18049891995","physics-artifact.json"),
        ("actions/artifacts/18050205757","official-artifact.json"),
    ):
        (out/name).write_bytes(get_metadata(path))
    for ident,size,digest,name in (
        (18049891995,36028,"78e39b24904006edb9056a2c96c42767ca8092ac4117e51e23548a1b7a2083a4","original-physics.zip"),
        (18050205757,4489862,"00a50949f52e92c89f8406263001beca59073c3bc3214031d669ff3b6647f54c","original-official.zip"),
    ):
        (out/name).write_bytes(get_archive(ident,size,digest))
        print(f"Authenticated origin artifact {ident}: {size} bytes SHA256 {digest}")
if __name__=="__main__":
    try:
        main()
    except Exception:
        # Traceback network exception URLs could contain a storage signature.
        # Fail closed without printing secret-bearing transport diagnostics.
        print("Immutable V1 origin retrieval failed (redacted transport or pin error).",file=sys.stderr)
        raise SystemExit(1)
