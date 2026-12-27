import subprocess, tempfile, hashlib, pathlib, engine
d = pathlib.Path(tempfile.mkdtemp()); src = d/"in.mp4"; out = d/"out.mp4"
subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i","testsrc=size=640x360:rate=25:duration=9",
  "-f","lavfi","-i","aevalsrc='if(between(t,3,6),0,0.5*sin(2*PI*440*t))':d=9","-c:v","libx264","-c:a","aac",str(src)],check=True)
before = hashlib.md5(src.read_bytes()).hexdigest()
for aspect,size in (("16:9",(1920,1080)),("9:16",(1080,1920))):
    r = engine.render(src,out,"1080",aspect); i = engine.probe(out)
    print(aspect, r["output_seconds"], i)
    assert (i["width"],i["height"])==size and abs(i["duration"]-r["output_seconds"])<0.2 and r["output_seconds"]<7
assert hashlib.md5(src.read_bytes()).hexdigest()==before
print("PASS")
