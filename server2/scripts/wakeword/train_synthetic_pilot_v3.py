"""Second candidate: both local synthetic voices; disjoint phrase holdout, no unseen speaker claim."""
import train_synthetic_pilot as base
from train_synthetic_pilot import *
from sklearn.neural_network import MLPClassifier
from openwakeword.model import Model
import importlib.metadata

HOLD_POS=['Bobik, hola','Escucha, Bobik','Bobik, por favor','Bobik, cómo estás','Hola, oye Bobik','Necesito ayuda, Bobik']
HOLD_NEG=['La bobina del motor','Bobby está en casa','No vi tu coche','Una bola pequeña','El robot se mueve','Roberto tiene frío','Buenos días a todos','Abre las ventanas traseras','Apaga la calefacción','Quiero ir a Madrid','Sigue recto','Gira a la derecha','La batería está baja','Busca una gasolinera','Necesito cargar el móvil','Estamos llegando a casa','Llama al servicio técnico','El barco está lejos','Un bolígrafo azul','Pon otra emisora','El coche está aparcado','Habla más despacio','Cuánto falta para llegar','Vamos por aquí','Volveré mañana']

def make_data(voices,holdout=False):
    xx=[]; yy=[]; names=[]
    positives=HOLD_POS if holdout else POS
    negatives=HOLD_NEG if holdout else NEG + [f'{prefix} {word}' for prefix in ['Oye','Hola','Escucha','Por favor'] for word in ['Bobby','Bobi','Boris','Robi','Bobina','Roberto','Bonito','móvil']]
    for vi,voice in enumerate(voices):
        for label,phrases,reps in [(1,positives,5 if holdout else 12),(0,negatives,2 if holdout else 3)]:
            for phrase in phrases:
                raw=synth(voice,phrase)
                for j in range(reps):
                    # New templates and intermediate playback speeds in holdout.
                    if holdout: raw_variant=resample(raw,int(len(raw)/1.045)).astype(np.float32)
                    else: raw_variant=raw
                    xx.append(augment(raw_variant,j)); yy.append(label); names.append(f'voice{vi}: {phrase}')
    for j in range(40 if holdout else 100):
        a=rng.normal(0,rng.uniform(0,1600),48000)
        xx.append(np.clip(a,-32768,32767).astype(np.int16)); yy.append(0); names.append('[generated noise]')
    return np.stack(xx),np.array(yy),names

def streaming_training(features,clips,labels):
    examples=[]; targets=[]
    np.random.seed(SEED)
    for clip,label in zip(clips,labels):
        features.reset()
        for j,offset in enumerate(range(0,len(clip)-1279,1280)):
            features(clip[offset:offset+1280])
            # Model suppresses first five predictions. Positive windows cover word region;
            # do not teach late silent tails of a positive clip as positive.
            if j<5 or (label and not 16<=j<=25): continue
            examples.append(features.feature_buffer[-16:].copy()); targets.append(label)
    return np.stack(examples),np.array(targets)

def main():
    np.random.seed(SEED)
    voices=[PiperVoice.load(str(ROOT/'models/piper'/name)) for name in ['es_ES-davefx-medium.onnx','es_AR-daniela-high.onnx']]
    print('Synthesizing v3 training',flush=True); tx,ty,tn=make_data(voices)
    print('Synthesizing v3 holdout',flush=True); vx,vy,vn=make_data(voices,True)
    features=AudioFeatures(melspec_model_path=str(OUT/'melspectrogram.onnx'),embedding_model_path=str(OUT/'embedding_model.onnx'),inference_framework='onnx',ncpu=2)
    print('Extracting actual streaming training states',tx.shape,vx.shape,flush=True)
    tw,y=streaming_training(features,tx,ty)
    X=tw.reshape(-1,1536); scale=StandardScaler().fit(X)
    print('Training MLP',X.shape,flush=True)
    model=MLPClassifier(hidden_layer_sizes=(64,32),alpha=1.,max_iter=180,random_state=SEED,batch_size=128,early_stopping=False).fit(scale.transform(X),y)
    nodes=[helper.make_node('Flatten',['input'],['flat'],axis=1),helper.make_node('Sub',['flat','mean'],['centered']),helper.make_node('Div',['centered','scale'],['scaled'])]
    initial=[numpy_helper.from_array(scale.mean_.astype(np.float32),'mean'),numpy_helper.from_array(scale.scale_.astype(np.float32),'scale')]
    last='scaled'
    for i,(w,b) in enumerate(zip(model.coefs_,model.intercepts_)):
        initial += [numpy_helper.from_array(w.astype(np.float32),f'w{i}'),numpy_helper.from_array(b.astype(np.float32),f'b{i}')]
        nodes += [helper.make_node('MatMul',[last,f'w{i}'],[f'm{i}']),helper.make_node('Add',[f'm{i}',f'b{i}'],[f'z{i}']),helper.make_node('Sigmoid' if i==len(model.coefs_)-1 else 'Relu',[f'z{i}'],['output' if i==len(model.coefs_)-1 else f'a{i}'])]
        last=f'a{i}'
    graph=helper.make_graph(nodes,'bobik_synthetic_pilot_v2',[helper.make_tensor_value_info('input',TensorProto.FLOAT,[None,16,96])],[helper.make_tensor_value_info('output',TensorProto.FLOAT,[None,1])],initial)
    exported=helper.make_model(graph,opset_imports=[helper.make_opsetid('',13)]); exported.ir_version=8; onnx.checker.check_model(exported)
    target=OUT/'bobik_experimental_v3.onnx'; onnx.save(exported,target)
    print('Validating actual streaming predict',flush=True)
    detector=Model(wakeword_models=[str(target)],inference_framework='onnx',melspec_model_path=str(OUT/'melspectrogram.onnx'),embedding_model_path=str(OUT/'embedding_model.onnx'))
    scores=[]
    for i,clip in enumerate(vx):
        detector.reset(); observed=[]
        for offset in range(0,len(clip)-1279,1280):
            prediction=detector.predict(clip[offset:offset+1280]); observed.append(float(next(iter(prediction.values()))))
        scores.append(max(observed,default=0.))
    scores=np.array(scores)
    rows=[{'threshold':t,'true_positive_clips':int(sum(scores[vy==1]>=t)),'positive_clips':int(sum(vy==1)),'false_positive_clips':int(sum(scores[vy==0]>=t)),'negative_clips':int(sum(vy==0))} for t in [.5,.65,.8,.9,.95,.99]]
    report={'status':'EXPERIMENTAL','seed':SEED,'method':'Both local synthetic voices train; MLP 64/32 on actual streaming feature buffers including startup negative states, positive windows indices16..25; actual Model.predict with 1280-sample streaming chunks; max score per clip','split':'Disjoint text templates and intermediate playback speed in holdout. BOTH speakers occur in training. No unseen speaker validation.','training_clips':len(tx),'heldout_clips':len(vx),'evaluation':rows,'heldout_clips_scores':[{'text':n,'label':int(y),'max_score':float(s)} for n,y,s in zip(vn,vy,scores)],'limitations':['Synthetic voices only; no unseen human speaker, real microphone, road, TV or room validation.','Synthetic noise is not field background.','Holdout is exploratory and has been reviewed during development. Keep OFF by default.'],'classifier_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'package_versions':{p:importlib.metadata.version(p) for p in ['openwakeword','onnxruntime','onnx','numpy','scipy','scikit-learn']},'feature_provenance':'FEATURE_SOURCE.json','voice_provenance':'../piper/SOURCE.json and ../piper/metadata/es_AR-daniela-high/SOURCE.json'}
    (OUT/'PILOT_REPORT_V3.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print(json.dumps(rows),flush=True)

if __name__=='__main__':main()
