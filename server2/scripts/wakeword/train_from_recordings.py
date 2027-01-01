"""Train an inactive candidate from the local BOBIK calibration recorder."""
import argparse,hashlib,json,random,shutil,sys,tempfile,wave
from datetime import datetime,timezone
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--data-dir',type=Path,required=True); p.add_argument('--output-dir',type=Path,required=True); a=p.parse_args()
    groups={label:sorted((a.data_dir/label).glob('*.wav')) for label in ['positive','negative']}
    for label,files in groups.items():
        if len(files)<20: p.error(f'Need at least 20 {label} WAV recordings; found {len(files)}. Record more samples in the calibration page.')
    from train_recordings import read_wav
    preprocessing = {}
    try:
        for label, files in groups.items():
            for file in files:
                _, preprocessing[file] = read_wav(file, label == 'positive', return_info=True)
    except (wave.Error, EOFError) as exc:
        raise ValueError(f'Muestra {file.name}: WAV no válido. Vuelve a grabarla.') from exc
    rng=random.Random(24031); manifest=[]
    a.output_dir.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_%f')
    unique=a.output_dir/f'bobik_user_candidate_{stamp}.onnx'
    with tempfile.TemporaryDirectory(prefix='bobik_calibration_') as temporary:
        staging=Path(temporary)
        for label,files in groups.items():
            files=list(files); rng.shuffle(files); heldout=max(2,len(files)//5)
            for i,file in enumerate(files):
                split='test' if i<heldout else 'train'; dest=staging/split/label/file.name; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(file,dest)
                manifest.append({'file':str(file.resolve()),'split':split,'label':label,'sha256':hashlib.sha256(file.read_bytes()).hexdigest(),'preprocessing':preprocessing[file]})
        # Train in this worker process so terminating a cancelled server job
        # cannot leave an orphaned training subprocess using CPU.
        from train_recordings import main as train_model
        original_args = sys.argv
        try:
            sys.argv = ['train_recordings.py', str(staging), '--output', str(unique)]
            train_model()
        finally:
            sys.argv = original_args
    report=json.loads(unique.with_suffix('.report.json').read_text(encoding='utf8'))
    report['recordings']=manifest; report['split']='Deterministic seed24031, 20% held-out WAV files per class. Same speaker may occur in both. Duplicate audio across split is rejected.'
    report['validation']='Manual review required. No automatic promotion or app activation. Small recording sets cannot establish field reliability.'
    canonical=a.output_dir/'bobik_user_candidate.onnx'; shutil.copy2(unique,canonical)
    report['candidate_file']=str(canonical.resolve()); report['archived_candidate_file']=str(unique.resolve())
    (a.output_dir/'REPORT_USER.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print('Candidate and REPORT_USER.json ready for review. Active model unchanged.',flush=True)

if __name__=='__main__':main()
