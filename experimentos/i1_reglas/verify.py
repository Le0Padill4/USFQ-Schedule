"""Pinned integration check; no checkout, dependency installation or network."""
import io,json,shutil,subprocess,sys,tarfile,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
PIN='17789b94f53489bbdb75bd7cad06f5ab157d82c9'
def main():
    build=ROOT/'build/i1-reglas-integradas';build.mkdir(parents=True,exist_ok=True)
    run=Path(tempfile.mkdtemp(prefix='run-',dir=build))
    data=subprocess.check_output(['git','-C',str(ROOT),'archive',PIN])
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:archive.extractall(run,filter='data')
    shutil.copy2(ROOT/'domain/curriculum_graph/rules.py',run/'domain/curriculum_graph/rules.py')
    shutil.copytree(Path(__file__).parent,run/'experimentos/i1_reglas',ignore=shutil.ignore_patterns('__pycache__'))
    cmd=[sys.executable,'-m','unittest','discover','-s','experimentos/i1_reglas','-v']
    p=subprocess.run(cmd,cwd=run,capture_output=True,text=True,encoding='utf-8')
    (run/'evidence.txt').write_text(p.stdout+p.stderr,encoding='utf-8')
    (run/'evidence.json').write_text(json.dumps({'pin':PIN,'command':cmd,'returncode':p.returncode},indent=2)+'\n')
    print(p.stdout+p.stderr);print('Evidence:',run)
    return p.returncode
if __name__=='__main__':raise SystemExit(main())
