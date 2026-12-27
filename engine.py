import json, re, subprocess

def probe(path):
    r = subprocess.run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)],capture_output=True,text=True)
    if r.returncode: raise ValueError("This file is not a readable video.")
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s["codec_type"]=="video"), None)
    dur = float(d["format"].get("duration",0))
    if not v or dur <= 0: raise ValueError("No video track found.")
    return {"duration":dur,"width":v["width"],"height":v["height"],
            "audio":any(s["codec_type"]=="audio" for s in d["streams"])}

def speech_parts(path, duration, noise=-35, gap=0.8, pad=0.15):
    r = subprocess.run(["ffmpeg","-hide_banner","-i",str(path),"-vn","-af",f"silencedetect=n={noise}dB:d={gap}","-f","null","-"],capture_output=True,text=True)
    if r.returncode: raise RuntimeError("Audio analysis failed: "+r.stderr[-300:])
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)",r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)",r.stderr)]
    ends += [duration]*(len(starts)-len(ends))
    keep, pos = [], 0.0
    for s,e in zip(starts,ends):
        if s+pad-pos > 0.2: keep.append([pos,s+pad])
        pos = max(pos,e-pad)
    if duration-pos > 0.2: keep.append([pos,duration])
    while len(keep) > 80:  # keeps the FFmpeg expression a safe size
        i = min(range(len(keep)-1), key=lambda i: keep[i+1][0]-keep[i][1])
        keep[i:i+2] = [[keep[i][0],keep[i+1][1]]]
    return keep

def render(src, out, res="1080", aspect="16:9", cut_silence=True, progress=lambda p:None):
    info = probe(src)
    if res not in ("720","1080","2160") or aspect not in ("16:9","9:16"): raise ValueError("Unsupported output setting.")
    if res=="2160" and max(info["width"],info["height"])<3840: raise ValueError("4K needs 4K source footage.")
    short = int(res); long = short*16//9
    w,h = (long,short) if aspect=="16:9" else (short,long)
    keep = [[0,info["duration"]]]
    if cut_silence and info["audio"]:
        keep = speech_parts(src,info["duration"])
        if not keep: raise ValueError("The whole video is silent. Turn off silence removal.")
    total = sum(b-a for a,b in keep)
    expr = "+".join(f"between(t,{a:.3f},{b:.3f})" for a,b in keep)
    vf = f"fps=30,select='{expr}',setpts=N/30/TB,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"
    cmd = ["ffmpeg","-y","-hide_banner","-loglevel","error","-i",str(src),"-map","0:v:0","-vf",vf]
    if info["audio"]:
        cmd += ["-map","0:a:0","-af",f"aresample=48000,asetnsamples=480,aselect='{expr}',asetpts=N/SR/TB","-c:a","aac","-b:a","192k"]
    cmd += ["-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-movflags","+faststart","-progress","pipe:1",str(out)]
    p = subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    log = []
    for line in p.stdout:
        m = re.match(r"out_time_us=(\d+)",line)
        if m: progress(min(99,int(int(m[1])/1e6/total*100)))
        elif "=" not in line: log.append(line)
    if p.wait(): raise RuntimeError("Render failed: "+"".join(log)[-300:])
    return {"original_seconds":round(info["duration"],2),"output_seconds":round(total,2),"timeline":keep}
