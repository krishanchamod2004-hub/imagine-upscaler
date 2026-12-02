import os, sys, threading, queue, subprocess, tempfile, shutil, time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageOps, ImageCms

BASE=Path(__file__).resolve().parent
ENGINE=BASE/'realesrgan-ncnn-vulkan.exe'
MODELS=BASE/'models'
EXT={'.jpg','.jpeg','.png','.webp','.bmp','.tif','.tiff'}
MODELS_SUPPORTED=('realesrgan-x4plus','realesrnet-x4plus','realesrgan-x4plus-anime')


def safe_stock_exif(path):
    """Whitelist benign descriptive EXIF tags only; intentionally drop GPS, camera and history.

    XMP/IPTC need their own parser and are NOT copied by Pillow.
    The source file is never modified.
    """
    allowed = {270, 315, 33432, 40091, 40092, 40093, 40094, 40095}
    with Image.open(path) as original:
        exif = original.getexif()
        clean = Image.Exif()
        for tag in allowed:
            value = exif.get(tag)
            if value is not None and isinstance(value, (str, bytes, int, tuple)):
                try:
                    clean[tag] = value
                except (TypeError, ValueError):
                    pass
        return clean.tobytes() if len(clean) else None


def safe_source(path):
    with Image.open(path) as original:
        original.load()
        original_exif=original.getexif()
        exif_copy=Image.Exif()
        for tag, value in original_exif.items():
            if tag not in (274, 34853):  # orientation baked into pixels; no GPS
                try: exif_copy[tag]=value
                except (ValueError, TypeError): pass
        exif_bytes=exif_copy.tobytes() if len(exif_copy) else None
        icc=original.info.get('icc_profile')
        img=ImageOps.exif_transpose(original)
        if img.mode not in ('RGB','RGBA'):
            img=img.convert('RGBA' if 'A' in img.getbands() else 'RGB')
        img=img.copy()
    return img,exif_bytes,icc


def srgb_image(img,source_icc):
    # Convert source-profile pixels into sRGB; fall back to RGB if profile broken.
    if img.mode=='RGBA':
        base=Image.new('RGB',img.size,(255,255,255))
        base.paste(img,mask=img.getchannel('A'))
        img=base
    elif img.mode!='RGB':
        img=img.convert('RGB')
    if source_icc:
        try:
            from io import BytesIO
            src=ImageCms.ImageCmsProfile(BytesIO(source_icc))
            dst=ImageCms.createProfile('sRGB')
            img=ImageCms.profileToProfile(img,src,dst,outputMode='RGB')
        except Exception:
            pass
    return img


def srgb_profile_bytes():
    try: return ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    except Exception: return None


def validate_jpg(path,expected_size):
    with Image.open(path) as test:
        test.load()
        if test.format!='JPEG' or test.size!=expected_size:
            raise ValueError('Output validation failed (format/dimensions).')
    if path.stat().st_size>45*1024*1024:
        raise ValueError('Output exceeds Adobe Stock 45MB guidance; adjust JPEG quality or dimensions.')
    if expected_size[0]*expected_size[1]<4_000_000:
        raise ValueError('Output is below Adobe Stock minimum 4 megapixels.')
    if expected_size[0]*expected_size[1]>100_000_000:
        raise ValueError('Output exceeds 100 megapixels.')

class App:
    def __init__(self,root):
        self.root=root; root.title('Adobe Stock Hybrid Upscaler v5 | GTX 970')
        root.geometry('860x720'); root.minsize(760,620)
        self.q=queue.Queue(); self.running=False; self.cancel=threading.Event()
        self.src=tk.StringVar(); self.dst=tk.StringVar(value=str(BASE/'output'))
        self.batch=tk.BooleanVar(value=False)
        self.mode=tk.StringVar(value='hybrid')
        self.model=tk.StringVar(value='realesrgan-x4plus')
        self.scale=tk.StringVar(value='2'); self.tile=tk.StringVar(value='128')
        self.quality=tk.IntVar(value=95)
        self.safe_metadata=tk.BooleanVar(value=True)
        self.gpu=tk.StringVar(value='0')
        self.build()
        root.after(90,self.drain)

    def build(self):
        root=self.root
        outer=ttk.Frame(root,padding=18); outer.pack(fill='both',expand=True)
        ttk.Label(outer,text='Adobe Stock Hybrid Upscaler v5',font=('Segoe UI',19,'bold')).pack(anchor='w')
        ttk.Label(outer,text='GPU Real-ESRGAN AI + CPU finishing, sRGB export, Adobe Stock Safe Metadata',wraplength=780).pack(anchor='w',pady=(4,14))
        frame=ttk.LabelFrame(outer,text='Input / Output',padding=10); frame.pack(fill='x',pady=6)
        ttk.Checkbutton(frame,text='Batch folder mode',variable=self.batch).grid(row=0,column=0,sticky='w',pady=4)
        ttk.Label(frame,text='Source image or folder').grid(row=1,column=0,sticky='w')
        ttk.Entry(frame,textvariable=self.src).grid(row=2,column=0,sticky='ew',pady=4)
        ttk.Button(frame,text='Browse',command=self.browse).grid(row=2,column=1,padx=8)
        ttk.Label(frame,text='Output folder').grid(row=3,column=0,sticky='w')
        ttk.Entry(frame,textvariable=self.dst).grid(row=4,column=0,sticky='ew',pady=4)
        ttk.Button(frame,text='Browse',command=lambda:self.pick_dir(self.dst)).grid(row=4,column=1,padx=8)
        frame.columnconfigure(0,weight=1)
        settings=ttk.LabelFrame(outer,text='Processing Settings',padding=12); settings.pack(fill='x',pady=8)
        ttk.Label(settings,text='Mode').grid(row=0,column=0,sticky='w')
        ttk.Combobox(settings,textvariable=self.mode,values=['hybrid','cpu_only'],state='readonly',width=16).grid(row=1,column=0,sticky='w',padx=(0,14))
        ttk.Label(settings,text='GPU AI model').grid(row=0,column=1,sticky='w')
        ttk.Combobox(settings,textvariable=self.model,values=MODELS_SUPPORTED,state='readonly',width=28).grid(row=1,column=1,sticky='w',padx=(0,14))
        ttk.Label(settings,text='Final scale').grid(row=0,column=2,sticky='w')
        ttk.Combobox(settings,textvariable=self.scale,values=['2','4'],state='readonly',width=7).grid(row=1,column=2,sticky='w')
        ttk.Label(settings,text='GPU Tile').grid(row=2,column=0,sticky='w',pady=(12,0))
        ttk.Combobox(settings,textvariable=self.tile,values=['64','128','256'],state='readonly',width=9).grid(row=3,column=0,sticky='w')
        ttk.Label(settings,text='GPU ID').grid(row=2,column=1,sticky='w',pady=(12,0))
        ttk.Entry(settings,textvariable=self.gpu,width=8).grid(row=3,column=1,sticky='w')
        ttk.Label(settings,text='JPEG Quality').grid(row=2,column=2,sticky='w',pady=(12,0))
        ttk.Spinbox(settings,from_=70,to=100,textvariable=self.quality,width=8).grid(row=3,column=2,sticky='w')
        ttk.Checkbutton(settings,text='Adobe Stock Safe Metadata (ON / OFF)',variable=self.safe_metadata).grid(row=4,column=0,columnspan=3,sticky='w',pady=(18,2))
        ttk.Label(settings,text='ON: remove GPS/camera/history; retain available EXIF title, keywords, author and copyright. Always embed sRGB.',wraplength=780).grid(row=5,column=0,columnspan=3,sticky='w',pady=(3,0))
        ttk.Label(settings,text='Hybrid: GPU does native 4× AI inference; CPU converts it to selected 2×/4× size and prepares JPEG.',wraplength=780).grid(row=6,column=0,columnspan=3,sticky='w',pady=(8,0))
        ttk.Label(settings,text='CPU-only: Lanczos resampling (NOT AI). Useful as fallback if Vulkan fails.',wraplength=780).grid(row=7,column=0,columnspan=3,sticky='w',pady=(3,0))
        row=ttk.Frame(outer);row.pack(fill='x',pady=12)
        self.start=ttk.Button(row,text='Start Upscaling',command=self.start_job);self.start.pack(side='left')
        self.stop=ttk.Button(row,text='Cancel',command=self.cancel.set,state='disabled');self.stop.pack(side='left',padx=8)
        self.status=ttk.Label(row,text='Ready');self.status.pack(side='right')
        logbox=ttk.LabelFrame(outer,text='Processing Log',padding=6);logbox.pack(fill='both',expand=True)
        self.log=tk.Text(logbox,state='disabled',height=12,wrap='word',font=('Consolas',9));self.log.pack(fill='both',expand=True)
        self.say('Safe Metadata ON keeps whitelisted EXIF rights/title/keywords where present; no GPS. XMP/IPTC and Content Credentials are not carried through this processing workflow.')

    def browse(self):
        if self.batch.get(): self.pick_dir(self.src)
        else:
            p=filedialog.askopenfilename(filetypes=[('Images','*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff')]);
            if p:self.src.set(p)
    def pick_dir(self,var):
        p=filedialog.askdirectory();
        if p:var.set(p)
    def say(self,msg):
        self.log.configure(state='normal');self.log.insert('end',msg+'\n');self.log.see('end');self.log.configure(state='disabled')
    def drain(self):
        try:
            while True:
                kind,value=self.q.get_nowait()
                if kind=='log':self.say(value)
                if kind=='done':
                    self.running=False;self.start.configure(state='normal');self.stop.configure(state='disabled');self.status.configure(text='Ready')
                    if value:messagebox.showinfo('Finished',value)
                if kind=='error':messagebox.showerror('Upscaler Error',value)
        except queue.Empty:pass
        self.root.after(90,self.drain)
    def start_job(self):
        if self.running:return
        src=Path(self.src.get().strip());out=Path(self.dst.get().strip());mode=self.mode.get()
        if not src.exists():messagebox.showerror('Input missing','Choose a valid input file or folder.');return
        if self.batch.get() and not src.is_dir() or not self.batch.get() and not src.is_file():messagebox.showerror('Input','File/folder mode mismatch.');return
        if mode=='hybrid':
            if not ENGINE.exists():messagebox.showerror('Engine missing','Copy realesrgan-ncnn-vulkan.exe next to upscaler.py');return
            if any(not (MODELS/(self.model.get()+ext)).exists() for ext in ('.bin','.param')):
                messagebox.showerror('Model missing',f'Missing model files in {MODELS}');return
        try:
            quality=int(self.quality.get());gpu=int(self.gpu.get());scale=int(self.scale.get());tile=int(self.tile.get())
            if quality<70 or quality>100 or gpu<0:raise ValueError()
        except (ValueError,tk.TclError):messagebox.showerror('Settings','Invalid JPEG quality, GPU ID, or settings.');return
        files=sorted(p for p in src.iterdir() if p.suffix.lower() in EXT) if self.batch.get() else [src]
        if not files:messagebox.showerror('Input','No supported images found.');return
        out.mkdir(parents=True,exist_ok=True)
        opts=dict(out=out,mode=mode,model=self.model.get(),scale=scale,tile=tile,gpu=gpu,quality=quality,safe_metadata=self.safe_metadata.get())
        self.running=True;self.cancel.clear();self.start.configure(state='disabled');self.stop.configure(state='normal');self.status.configure(text='Processing…')
        threading.Thread(target=self.worker,args=(files,opts),daemon=True).start()
    def worker(self,files,o):
        good=0;bad=0
        for i,path in enumerate(files,1):
            if self.cancel.is_set():break
            self.q.put(('log',f'[{i}/{len(files)}] {path.name}'))
            try:
                target=self.process(path,o)
                self.q.put(('log',f'  SUCCESS: {target.name}'));good+=1
            except Exception as e:
                bad+=1;self.q.put(('log',f'  ERROR: {str(e)}'))
        self.q.put(('done',f'Success: {good}\nFailed: {bad}\nOutput: {o["out"]}'))
    def process(self,path,o):
        source,exif,icc=safe_source(path)
        safe_exif=safe_stock_exif(path) if o['safe_metadata'] else None
        w,h=source.size
        expected=(w*o['scale'],h*o['scale'])
        if not 4_000_000<=expected[0]*expected[1]<=100_000_000:
            raise ValueError(f'Final resolution {expected} is outside 4–100MP. Choose a different scale/source.')
        with tempfile.TemporaryDirectory(prefix='stock_upscale_') as folder:
            folder=Path(folder)
            temp_input=folder/'input.png';source.save(temp_input,'PNG')
            if o['mode']=='hybrid':
                temp_result=folder/'ai_4x.png'
                cmd=[str(ENGINE),'-i',str(temp_input),'-o',str(temp_result),'-m',str(MODELS),'-n',o['model'],'-s','4','-t',str(o['tile']),'-g',str(o['gpu']),'-j','1:1:1','-f','png']
                self.q.put(('log',f'  GPU Real-ESRGAN 4× (tile {o["tile"]}); CPU finishing {o["scale"]}×'))
                p=subprocess.run(cmd,cwd=str(BASE),capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                if p.returncode!=0:raise RuntimeError((p.stderr or p.stdout or 'Real-ESRGAN failed')[-1300:])
                if not temp_result.exists():raise RuntimeError('GPU engine did not create an image.')
                with Image.open(temp_result) as f:
                    f.load()
                    if f.size!=(w*4,h*4):raise RuntimeError(f'GPU result size {f.size} does not match expected {(w*4,h*4)}')
                    processed=f.copy()
                if o['scale']==2:processed=processed.resize(expected,Image.Resampling.LANCZOS)
            else:
                self.q.put(('log','  CPU-only Lanczos resize (not AI inference).'))
                processed=source.resize(expected,Image.Resampling.LANCZOS)
            processed=srgb_image(processed,icc)
            stem=path.stem+'_stock_'+o['mode']+'_'+str(o['scale'])+'x'
            target=o['out']/(stem+'.jpg')
            n=2
            while target.exists():
                target=o['out']/(stem+f'_{n}.jpg');n+=1
            save_opts=dict(format='JPEG',quality=o['quality'],subsampling=0,optimize=True)
            profile=srgb_profile_bytes()
            if profile:save_opts['icc_profile']=profile
            # ON: selective EXIF whitelist (no GPS/camera/software history).
            # OFF: retain conventional source EXIF except GPS and baked Orientation.
            # Neither mode copies XMP/IPTC/JUMBF/C2PA; altered pixels invalidate original
            # cryptographic credentials, so never misrepresent this as preserving C2PA.
            chosen_exif=safe_exif if o['safe_metadata'] else exif
            if chosen_exif:save_opts['exif']=chosen_exif
            staging=folder/'export.jpg'
            processed.save(staging,**save_opts)
            validate_jpg(staging,expected)
            shutil.move(str(staging),str(target))
            self.q.put(('log',f'  {expected[0]}×{expected[1]} | {target.stat().st_size/1024/1024:.1f} MB | Safe Metadata: {o["safe_metadata"]}'))
            return target

if __name__=='__main__':
    root=tk.Tk();App(root);root.mainloop()
