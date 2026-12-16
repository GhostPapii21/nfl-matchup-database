import sys, subprocess, os
# usage: sheets.py GID step start dur
g=sys.argv[1]; step=sys.argv[2] if len(sys.argv)>2 else '2'; ss=sys.argv[3] if len(sys.argv)>3 else '0'; t=sys.argv[4] if len(sys.argv)>4 else '9999'
out='/tmp/w14p3/sheets/%s/%s_%s'%(g,ss,step); os.makedirs(out,exist_ok=True)
vf="fps=1/%s,scale=400:-1,drawtext=text='%%{pts\\:hms\\:%s}':x=5:y=5:fontsize=20:fontcolor=yellow:box=1:boxcolor=black,tile=3x4"%(step,ss)
r=subprocess.run(['ffmpeg','-y','-loglevel','error','-ss',ss,'-t',t,'-i','/tmp/w14p3/vid/2026_14_%s.mp4'%g,'-vf',vf,out+'/s_%02d.jpg'],capture_output=True,text=True)
print(r.stderr[-300:], sorted(os.listdir(out)))
