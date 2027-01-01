"""Reproducible synthetic BOBIK pilot. No microphone or external audio datasets."""
import hashlib, json, wave, io, math
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly, resample
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
import onnx
from onnx import helper, numpy_helper, TensorProto
import onnxruntime as ort
from piper import PiperVoice
from openwakeword.utils import AudioFeatures

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'models/wakeword'
SEED=24031
rng=np.random.default_rng(SEED)
POS=['Bobik','¡Bobik!','Oye, Bobik','Hola Bobik','Bobik, escucha','Bobik, ven']
NEG=['Bobby','Bobi','Boris','Robi','Boli','Botic','Bobina','Robótica','Móvil','David','Bonito','Un poquito','Voy aquí','No vi','Pobre','Bobi qué','Buenos días','Hola, cómo estás','Enciende la luz','Apaga el motor','Abre la puerta','Cierra la ventana','Llama a casa','Qué hora es','Sube el volumen','Baja el volumen','Tengo hambre','Vamos al coche','Hay mucho tráfico','El perro está aquí','Música por favor','Está lloviendo','No quiero nada','Gracias','Adiós','Tengo frío','La radio está encendida','Vamos a la calle','Busca la dirección','Necesito ayuda']

def synth(voice,text):
    buf=io.BytesIO()
    with wave.open(buf,'wb') as w: voice.synthesize_wav(text,w)
    buf.seek(0)
    with wave.open(buf,'rb') as w:
        sr=w.getframerate(); a=np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(np.float32)
    return resample_poly(a,16000,sr).astype(np.float32)

def augment(a,index):
    speed=[.8,.9,1.,1.1,1.22][index%5]
    a=resample(a,max(1,int(len(a)/speed))).astype(np.float32)
    clip=np.zeros(48000,dtype=np.float32)
    start=int(rng.uniform(.25,.65)*16000)
    a=a[:len(clip)-start]
    clip[start:start+len(a)]=a*rng.uniform(.45,1.05)
    noise=rng.normal(0,rng.uniform(10,180),len(clip))
    return np.clip(clip+noise,-32768,32767).astype(np.int16)

def clips(voice,holdout=False):
    xx=[]; yy=[]; names=[]
    for label,phrases,reps in [(1,POS,5 if holdout else 10),(0,NEG,2 if holdout else 3)]:
        for text in phrases:
            raw=synth(voice,text)
            for j in range(reps):
                xx.append(augment(raw,j)); yy.append(label); names.append(text)
    for j in range(20 if holdout else 40):
        t=np.arange(48000)/16000
        a=rng.normal(0,rng.uniform(0,1200),48000)
        if j%3==0:a+=rng.uniform(50,500)*np.sin(2*np.pi*rng.uniform(60,800)*t)
        xx.append(np.clip(a,-32768,32767).astype(np.int16)); yy.append(0); names.append('[generated noise/silence]')
    return np.stack(xx),np.array(yy),names

def windows(emb):
    return np.stack([emb[:,j:j+16,:] for j in range(emb.shape[1]-15)],axis=1)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    print('Synthesizing training voice',flush=True)
    train_voice=PiperVoice.load(str(ROOT/'models/piper/es_ES-davefx-medium.onnx'))
    tx,ty,tn=clips(train_voice)
    print('Synthesizing held-out voice',flush=True)
    test_voice=PiperVoice.load(str(ROOT/'models/piper/es_AR-daniela-high.onnx'))
    vx,vy,vn=clips(test_voice,True)
    features=AudioFeatures(melspec_model_path=str(OUT/'melspectrogram.onnx'),embedding_model_path=str(OUT/'embedding_model.onnx'),inference_framework='onnx',ncpu=2)
    print('Embedding',tx.shape,vx.shape,flush=True)
    tw=windows(features.embed_clips(tx,batch_size=16,ncpu=2)); vw=windows(features.embed_clips(vx,batch_size=16,ncpu=2))
    X=tw.reshape(-1,1536); y=np.repeat(ty,tw.shape[1])
    scale=StandardScaler().fit(X)
    model=LogisticRegression(C=.03,class_weight='balanced',random_state=SEED,max_iter=1500).fit(scale.transform(X),y)
    weights=(model.coef_[0]/scale.scale_).astype(np.float32).reshape(1536,1)
    bias=np.array([model.intercept_[0]-np.sum(model.coef_[0]*scale.mean_/scale.scale_)],dtype=np.float32)
    graph=helper.make_graph([helper.make_node('Flatten',['input'],['flat'],axis=1),helper.make_node('MatMul',['flat','weights'],['linear']),helper.make_node('Add',['linear','bias'],['logits']),helper.make_node('Sigmoid',['logits'],['output'])],'bobik_synthetic_pilot',[helper.make_tensor_value_info('input',TensorProto.FLOAT,[None,16,96])],[helper.make_tensor_value_info('output',TensorProto.FLOAT,[None,1])],[numpy_helper.from_array(weights,'weights'),numpy_helper.from_array(bias,'bias')])
    exported=helper.make_model(graph,opset_imports=[helper.make_opsetid('',13)],producer_name='bobik synthetic pilot'); exported.ir_version=8
    onnx.checker.check_model(exported)
    target=OUT/'bobik_experimental.onnx'; onnx.save(exported,target)
    sess=ort.InferenceSession(str(target),providers=['CPUExecutionProvider'])
    train_scores=sess.run(None,{'input':tw.reshape(-1,16,96).astype(np.float32)})[0].reshape(len(tx),-1).max(axis=1)
    scores=sess.run(None,{'input':vw.reshape(-1,16,96).astype(np.float32)})[0].reshape(len(vx),-1).max(axis=1)
    rows=[]
    for threshold in [.5,.65,.8,.9,.95]:
        rows.append({'threshold':threshold,'true_positive_clips':int(np.sum(scores[vy==1]>=threshold)),'positive_clips':int(sum(vy==1)),'false_positive_clips':int(np.sum(scores[vy==0]>=threshold)),'negative_clips':int(sum(vy==0))})
    report={'status':'EXPERIMENTAL','seed':SEED,'method':'Logistic regression on official openWakeWord 16x96 embeddings; manual ONNX export; clip score is maximum over every available overlapping 16-frame window','training_voice':'es_ES-davefx-medium','heldout_voice':'es_AR-daniela-high','training_clips':len(tx),'heldout_clips':len(vx),'train_positive_min':float(train_scores[ty==1].min()),'train_negative_max':float(train_scores[ty==0].max()),'evaluation':rows,'positive_phrases':POS,'negative_phrases':NEG,'heldout_clips_scores':[{'text':n,'label':int(y),'max_score':float(s)} for n,y,s in zip(vn,vy,scores)],'limitations':['Synthetic speech only; no human microphone, room, road, television or field validation.','Held-out voice is synthetic and shares the Piper synthesis family.','Thresholds are exploratory; model must remain disabled by default.','Generated noise is not a substitute for representative negative recordings.'],'classifier_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'sources':[]}
    for p in [ROOT/'models/piper/es_ES-davefx-medium.onnx',ROOT/'models/piper/es_AR-daniela-high.onnx',OUT/'melspectrogram.onnx',OUT/'embedding_model.onnx']:
        report['sources'].append({'file':str(p.relative_to(ROOT)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    (OUT/'PILOT_REPORT.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print(json.dumps(rows),flush=True)
    print('Wrote',target,flush=True)

if __name__=='__main__':main()
