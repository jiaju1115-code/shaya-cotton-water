"""Run the public Python 7.3 port via its native standalone interface in isolated disposable folders."""
from inputs import *
import sys,zipfile,hashlib,os,subprocess,shutil,urllib.request
REV='e253f7143ac753f83fff19048b983f46e655290f'
GUI='https://github.com/KUL-RSDA/AquaCrop/releases/download/v7.3_typofix/'
def bundle(name,url,digest):
    f=CACHE/name
    if not f.exists():
        urllib.request.urlretrieve(url,f)
    assert hashlib.sha256(f.read_bytes()).hexdigest()==digest
    return zipfile.ZipFile(f)
def install():
    z=bundle('python73.zip','https://codeload.github.com/javad-rzvn/fao-AquaCrop/zip/'+REV,
             '45a5b9f7edf522749f2c3ee9756777275812ed37203fa70fe58c272b455af6e9')
    s=CACHE/'acsrc'
    for path in z.namelist():
        if path.endswith('.py') and '/src/' in path:
            a=s/path.split('/src/')[1]
            a.parent.mkdir(exist_ok=True,parents=True)
            a.write_bytes(z.read(path))
    # Python mirror at REV misses the 5th argument at the first of two call sites.
    # Supply the existing local time as in the second call. It cancels algebraically.
    a=s/'modules/simul.py'
    txt=a.read_text('utf8')
    mark='tfictive = RequiredTimeNew(\n        GetCCiPrev(),\n        GetCrop_CCoAdjusted(),\n        CCxSF,\n        CGCadjusted\n    )'
    assert txt.count(mark)==1
    a.write_text(txt.replace(mark,mark.replace('CGCadjusted','CGCadjusted, VirtualTimeCC')),'utf8')
    b=bundle('GUI_AC7.3.zip',GUI+'GUI_AC7.3.zip','e0b3dd2eae730b088588fdaf172d0ae0af6318b7d309a7d1be442f647bd2c5ce')
    for name in ['Cotton.CRO','ExampleMulch.MAN','Loam.SOL','MaunaLoa.CO2']:
        a=next(k for k in b.namelist() if k.endswith('/'+name))
        (s/name).write_bytes(b.read(a))
def prepare(folder,rows):
    t=folder/'testcase'
    data=t/'DATA'
    s=CACHE/'acsrc'
    for p in [data,t/'LIST',t/'OUTP',t/'SIMUL',t/'PARAM',folder/'work']:p.mkdir(exist_ok=True,parents=True)
    def template(name,edits):
        lines=(s/name).read_text('latin1').splitlines()
        for i,v in edits.items():
            lines[i-1]='     '+str(v)+'   : input'
        return '\n'.join(lines)+'\n'
    (data/'C.CRO').write_text(template('Cotton.CRO',{38:1.0,55:169}),'utf8')
    (data/'S.SOL').write_text(template('Loam.SOL',{}).replace('31.0  15.0','30.0  13.0'),'utf8')
    for u in [70,77,80,90]:
        (data/f'M{u}.MAN').write_text(template('ExampleMulch.MAN',{4:u}),'utf8')
    shutil.copyfile(s/'MaunaLoa.CO2',t/'SIMUL/MaunaLoa.CO2')
    (t/'SIMUL/DailyResults.SIM').write_text(' 1 : water\n 2 : growth\n 4 : salt\n 7 : climate\n')
    (t/'SIMUL/AggregationResults.SIM').write_text('0 : none\n')
    names=[]
    for idx,(label,yr,x,mulch,ec) in enumerate(rows):
        name=f'A{idx:04}'
        names.append(name+'.PRO')
        start=(pd.Timestamp(yr,1,1)-pd.Timestamp(1901,1,1)).days+100
        df=D.loc[D.YEAR==yr]
        w='W'+str(yr)
        for ext,cols in [('Tnx',['T2M_MIN','T2M_MAX']),('ETo',['ET0']),('PLU',['PRECTOTCORR'])]:
            p=data/(w+'.'+ext)
            with p.open('w') as f:
                f.write('Shaya\n1 : daily\n1 : day\n1 : month\n%d : year\n\n weather\n========\n'%yr)
                np.savetxt(f,df[cols].values,fmt='%.6f')
        (data/(w+'.CLI')).write_text('Shaya\n7.3 : version\n'+w+'.Tnx\n'+w+'.ETo\n'+w+'.PLU\nMaunaLoa.CO2\n')
        ir='Shaya\n4.0 : version\n5 : drip\n35 : wetted\n1 : manual\n\nDay Depth ECw\n=================\n'
        ir+=''.join(f'{i+1:6d} {int(q):6d} {ec:.2f}\n' for i,q in enumerate(rounded(x)) if q>0)
        (data/(name+'.IRR')).write_text(ir)
        pro='Shaya\n7.3 : version\n1 : year\n'+''.join(f'{i:7d}  : date\n' for i in [start,start+168]*2)
        for k,item in enumerate([w+'.CLI',w+'.Tnx',w+'.ETo',w+'.PLU','MaunaLoa.CO2',None,'C.CRO',name+'.IRR',f'M{mulch}.MAN','S.SOL',None,None,None,None]):
            path="'./SIMUL/'" if k==4 else "'./DATA/'"
            pro+=f'-- {k} file\n'+('   '+item+'\n   '+path+'\n' if item else '   (None)\n   (None)\n')
        (t/'LIST'/(name+'.PRO')).write_text(pro)
    (t/'LIST/ListProjects.txt').write_text('\n'.join(names)+'\n')
    return t
def worker(job):
    j,rows=job
    f=CACHE/f'batch{j}_{rows[0][0]}'
    t=prepare(f,rows)
    with (f/'stdout').open('w') as out:
        code="import sys; sys.path.insert(0,sys.argv[1]); from modules.startunit import StartTheProgram; StartTheProgram()"
        subprocess.run([sys.executable,'-B','-X','utf8','-c',code,str(CACHE/'acsrc')],cwd=f/'work',stdout=out,stderr=subprocess.STDOUT,check=True,timeout=900)
    return t
def calc(job):
    j,rows=job
    t=worker(job)
    log=(t/'OUTP/ListProjectsLoaded.OUT').read_text()
    assert log.count('Project loaded')==len(rows),log[-400:]
    acc=[]
    for idx,(label,yr,x,mulch,ec) in enumerate(rows):
        pre=f'A{idx:04}PRO'
        agg=(t/'OUTP'/(pre+'season.OUT')).read_text().splitlines()
        r=dict(zip(agg[2].split()[1:],map(float,agg[4].split()[1:-1])))
        a=np.loadtxt(t/'OUTP'/(pre+'day.OUT'),skiprows=4)
        assert len(a)==169 and np.array_equal(a[:,7],rounded(x)),(label,yr,len(a),r['Irri'],sum(rounded(x)))
        assert abs(old.P[yr-2000].sum()-r['Rain'])<.11 and abs(old.ET0[yr-2000].sum()-r['ETo'])<.15
        b=dict(plan=label,year=yr,mulch=mulch,ECw=ec,I=r['Irri'],Y=r['Y(fresh)'],dry=r['Y(dry)'],HI=r['HI']/100,
               M=r['BioMass'],CC=a[:,30].max()/100,E=r['E'],T=r['Tr'],ET=r['E']+r['Tr'],DP=r['Drain'],RO=r['Runoff'],
               saltIn=r['SaltIn'],saltOut=r['SaltOut'],saltEnd=r['SaltProf'],ECe=a[-1,53],saltStress=r['SaltStr'],
               balance=360+r['Rain']+r['Irri']-r['Runoff']-r['Drain']-r['E']-r['Tr']-a[-1,5])
        for m in range(4):
            b[f'CC{m+1}']=a[ST==m,30].mean()/100
            b[f'K{m+1}']=1-np.maximum(a[ST==m,26],0).mean()/100
        acc.append(b)
    print('batch',j,len(rows),flush=True)
    return acc
def run(rows,name):
    from concurrent.futures import ThreadPoolExecutor
    install()
    with ThreadPoolExecutor(max_workers=6) as pool:
        arr=pool.map(calc,[(i//30,rows[i:i+30]) for i in range(0,len(rows),30)])
        df=pd.DataFrame([item for q in arr for item in q])
    save(df,name)
    print(df.groupby('plan')[['Y','ET','balance']].mean())
if __name__=='__main__':
    rows=[(key,2000+i,x[i],70,0.) for key,x in cases().items() for i in Y]
    obs,xx=field()
    rows.extend((f'trial{k}',r.year,xx[k],70,0.) for k,r in obs.iterrows())
    for ec in [1.5,5.0]:
        rows.extend((f'EC{ec}',2000+i,BASE,70,ec) for i in Y)
    run(rows,'ac_reference')
