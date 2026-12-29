"""An update over an older version: install.sh in an empty home, with small stand-ins for the program and for Claude Code. upgrade.py [install.sh]"""
import hashlib,os,platform,re,subprocess,sys,tempfile
from pathlib import Path
sha=lambda b:hashlib.sha256(b).hexdigest(); I=Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).parent.parent/"install.sh").read_text(); me=f"{platform.system()}-{platform.machine()}"
with tempfile.TemporaryDirectory(prefix="aladdone-upgrade-") as d:
    d=Path(d); (d/"bin").mkdir(); (d/"from").mkdir(); c=d/"bin/claude"; c.write_text("#!/bin/sh\nexit 0\n"); c.chmod(0o755); app=d/".local/share/aladdone-app"
    def version(v,program,bundle):
        (d/f"from/aladdone-{me}").write_bytes(program); (d/"from/aladdone.mcpb").write_bytes(bundle)
        s=re.sub(r"(?m)^VERSION=\S+","VERSION="+v,I); s=re.sub(r"(?m)^START=\w+","START="+sha(bundle),s); s=re.sub(r'(?s)(?<=\nSUMS=").*?(?=")',f"{me} {sha(program)} 1",s); (d/"i.sh").write_text(s)
        r=subprocess.run(["sh",str(d/"i.sh")],env={"HOME":str(d),"PATH":f"{d}/bin:{os.environ['PATH']}","ALADDONE_FROM":(d/"from").as_uri()},capture_output=True,text=True)
        assert r.returncode==0 and (app/"aladdone").read_bytes()==program and (app/"plugin/aladdone.mcpb").read_bytes()==bundle and not [*app.rglob("*.part")],(v,r.stderr[-400:])
    version("1.0",b"a"*9000,b"b"*3000); version("1.1",b"c"*9500,b"d"*3500); version("1.2",b"e"*5000,b"f"*2000); version("1.2",b"e"*5000,b"f"*2000)          # longer, shorter, the same again
print("ALL RIGHT: an update replaces the older version in one go")
