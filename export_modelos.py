# =============================================================================
# export_modelos.py — Fase 0: exporta los 2 modelos del proyecto a modelos_dashboard\
#   - temporal_rf.joblib + temporal_meta.json        (alerta temprana, RandomForest)
#   - clasificacion_susc.joblib + clasificacion_meta.json  (susceptibilidad, GradientBoosting)
#   - susceptibilidad_quebradas.geojson              (mapa de susceptibilidad por celda)
#   - README.md
# 100% LOCAL (PySpark + sklearn). seed=42. No balanceo en el export (modelos de despliegue).
# =============================================================================
import sys, os, json
import numpy as np, pandas as pd
import joblib
np.random.seed(42)
sys.path.insert(0, r"C:\Users\marks\Documents\Piero\BigData\Codigo\01_Bronze_local")
from local_setup import spark, SCHEMA_NAME
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import (confusion_matrix, matthews_corrcoef, average_precision_score, roc_auc_score)
SEED=42; S=SCHEMA_NAME
ROOT=r"C:\Users\marks\Documents\Piero\BigData"
OUT=os.path.join(ROOT,"modelos_dashboard"); os.makedirs(OUT, exist_ok=True)
TEMP_CSV=os.path.join(ROOT,r"Codigo\05_Serie_Tiempo_local\modelos_local\metricas_temporal_FINAL.csv")

def cm_metrics(y,proba,thr):
    pred=(proba>=thr).astype(int); tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel()
    rec=tp/(tp+fn) if tp+fn else 0.0; prec=tp/(tp+fp) if tp+fp else 0.0
    f1=2*prec*rec/(prec+rec) if prec+rec else 0.0; f2=5*prec*rec/(4*prec+rec) if 4*prec+rec else 0.0
    mcc=matthews_corrcoef(y,pred) if (tp+fp) and (tp+fn) and (tn+fp) and (tn+fn) else 0.0
    return dict(TP=int(tp),FP=int(fp),TN=int(tn),FN=int(fn),recall=round(rec,4),precision=round(prec,4),
                f1=round(f1,4),f2=round(f2,4),mcc=round(mcc,4))

# =========================================================================
# MODELO 1 — TEMPORAL (alerta temprana, RandomForest @ umbral calibrado 0.07)
# =========================================================================
print("=== MODELO 1: TEMPORAL (RandomForest) ===")
dft=spark.table(f"{S}.gold_features_temporal").toPandas()
dft["fecha"]=pd.to_datetime(dft["fecha"]); dft["anio"]=dft["fecha"].dt.year
NUM_T=["elevacion_m","pendiente_grados","aspecto_sin","aspecto_cos","curvatura_plan","curvatura_perfil","tri","twi",
       "dist_drenaje_m","dist_falla_m","ndvi_promedio","precip_instantanea","precip_3h","precip_24h","precip_72h",
       "temperatura","humedad","viento"]
litos_t=sorted(dft.loc[dft.anio<=2018,"litologia"].dropna().unique().tolist())
med_t=dft.loc[dft.anio<=2018,NUM_T].median()
def feat_t(d):
    X=d[NUM_T].copy().fillna(med_t)
    for L in litos_t: X["lito_"+str(L)]=(d["litologia"]==L).astype(int)
    return X
Xt=feat_t(dft); yt=dft["label"].values.astype(int); COLS_T=list(Xt.columns)
# despliegue: entrena en TODOS los datos (2003-2020) con los mejores hiperparametros tuneados
rf=RandomForestClassifier(n_estimators=100,max_depth=10,random_state=SEED,n_jobs=-1).fit(Xt.values,yt)
UMBRAL_T=0.07
# metricas honestas (out-of-sample) leidas del experimento validado
mt=pd.read_csv(TEMP_CSV).set_index("modelo").loc["RandomForest"]
joblib.dump({"model":rf,"cols":COLS_T,"num":NUM_T,"litologias":litos_t,
             "medians":{k:float(v) for k,v in med_t.items()},"umbral":UMBRAL_T,"seed":SEED},
            os.path.join(OUT,"temporal_rf.joblib"))
meta_t={"nombre":"Modelo temporal de alerta temprana de huaicos","algoritmo":"RandomForestClassifier (sklearn)",
        "hiperparametros":{"n_estimators":100,"max_depth":10,"random_state":SEED},
        "tabla_entrenamiento":f"{S}.gold_features_temporal","n_total":int(len(dft)),"positivos":int(yt.sum()),
        "entrenado_en":"TODOS los datos 2003-2020 (despliegue)","n_features":len(COLS_T),
        "features_numericas":NUM_T,"litologias_OHE":litos_t,"orden_columnas":COLS_T,
        "umbral_decision":UMBRAL_T,"umbral_origen":"calibrado por MCC en CV temporal del train (no en test)",
        "metricas_test_2019_2020_umbral_0.07":{"recall":float(mt["recall"]),"precision":float(mt["precision"]),
            "f1":float(mt["f1"]),"f2":float(mt["f2"]),"mcc":float(mt["mcc"]),
            "auc_pr":float(mt["auc_pr"]),"auc_roc":float(mt["auc_roc"])},
        "nota":"AUC-PR/AUC-ROC no dependen del umbral. El test 2019-2020 tiene ~46% positivos -> precision optimista.",
        "uso":"X = features (orden_columnas); proba = model.predict_proba(X)[:,1]; alerta = proba>=umbral_decision"}
json.dump(meta_t, open(os.path.join(OUT,"temporal_meta.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"  temporal_rf.joblib OK (n={len(dft)}, features={len(COLS_T)}, umbral={UMBRAL_T})")

# =========================================================================
# MODELO 2 — SUSCEPTIBILIDAD (mapa estatico, GradientBoosting ~ GBT)
# =========================================================================
print("=== MODELO 2: SUSCEPTIBILIDAD (GradientBoosting) ===")
dfs=spark.table(f"{S}.gold_susc_buffer").toPandas()
TGT="is_huaico" if "is_huaico" in dfs.columns else "label"
NUM_S=["pendiente_grados","dist_drenaje_m","dist_falla_m","ndvi_promedio","twi","tri",
       "elevacion_m","aspecto_sin","aspecto_cos","curvatura_plan","curvatura_perfil"]
litos_s=sorted(dfs["litologia"].dropna().unique().tolist())
med_s=dfs[NUM_S].median()
def feat_s(d):
    X=d[NUM_S].copy().fillna(med_s)
    for L in litos_s: X["lito_"+str(L)]=(d["litologia"]==L).astype(int)
    return X
Xs=feat_s(dfs); ys=dfs[TGT].astype(int).values; COLS_S=list(Xs.columns)
# metricas honestas: holdout estratificado 80/20 (seed=42)
Xtr,Xte, ytr_s,yte_s = train_test_split(Xs.values,ys,test_size=0.2,random_state=SEED,stratify=ys)
gb_eval=GradientBoostingClassifier(random_state=SEED).fit(Xtr,ytr_s)
pr_eval=gb_eval.predict_proba(Xte)[:,1]
aucpr_s=average_precision_score(yte_s,pr_eval); aucroc_s=roc_auc_score(yte_s,pr_eval)
m05=cm_metrics(yte_s,pr_eval,0.5)
# despliegue: refit en TODAS las celdas del corredor de quebradas
gb=GradientBoostingClassifier(random_state=SEED).fit(Xs.values,ys)
joblib.dump({"model":gb,"cols":COLS_S,"num":NUM_S,"litologias":litos_s,
             "medians":{k:float(v) for k,v in med_s.items()},"seed":SEED},
            os.path.join(OUT,"clasificacion_susc.joblib"))
meta_s={"nombre":"Modelo de susceptibilidad a huaicos (mapa estatico)","algoritmo":"GradientBoostingClassifier (sklearn)",
        "tabla_entrenamiento":f"{S}.gold_susc_buffer (corredor de quebradas, buffer 500m + dist_drenaje<=500m)",
        "n_total":int(len(dfs)),"positivos":int(ys.sum()),"ratio_desbalance":f"{(len(dfs)-ys.sum())/max(ys.sum(),1):.1f}:1",
        "entrenado_en":"TODAS las celdas del corredor (despliegue)","n_features":len(COLS_S),
        "features_numericas":NUM_S,"litologias_OHE":litos_s,"orden_columnas":COLS_S,
        "metricas_holdout_80_20_seed42_umbral_0.5":{**m05,"auc_pr":round(aucpr_s,4),"auc_roc":round(aucroc_s,4)},
        "nota":"Predice susceptibilidad DENTRO del corredor de quebradas (no en todo Lima Este). Pocos positivos -> preliminar.",
        "uso":"X = features (orden_columnas); susceptibilidad = model.predict_proba(X)[:,1]"}
json.dump(meta_s, open(os.path.join(OUT,"clasificacion_meta.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"  clasificacion_susc.joblib OK (n={len(dfs)}, features={len(COLS_S)}, holdout AUC-PR={aucpr_s:.3f})")

# =========================================================================
# GEOJSON — mapa de susceptibilidad por celda (corredor de quebradas)
# =========================================================================
print("=== GEOJSON susceptibilidad ===")
suscep=gb.predict_proba(Xs.values)[:,1]
feats=[]
for (_,row),p in zip(dfs.iterrows(),suscep):
    feats.append({"type":"Feature",
        "geometry":{"type":"Point","coordinates":[round(float(row["longitude"]),6),round(float(row["latitude"]),6)]},
        "properties":{"susceptibilidad":round(float(p),4),"is_huaico":int(row[TGT]),
                      "dist_drenaje_m":round(float(row["dist_drenaje_m"]),1)}})
gj={"type":"FeatureCollection","name":"susceptibilidad_quebradas",
    "crs":{"type":"name","properties":{"name":"urn:ogc:def:crs:OGC:1.3:CRS84"}},"features":feats}
json.dump(gj, open(os.path.join(OUT,"susceptibilidad_quebradas.geojson"),"w",encoding="utf-8"), ensure_ascii=False)
print(f"  susceptibilidad_quebradas.geojson OK ({len(feats)} celdas)")

# =========================================================================
# README.md
# =========================================================================
readme=f"""# modelos_dashboard — modelos exportados (proyecto huaicos)

Modelos listos para servir en un dashboard. Cargar con `joblib.load(...)`; cada `.joblib` es un dict
con `model` (estimador sklearn) + spec de features (`cols`, `num`, `litologias`, `medians`, `umbral`).

## 1. Modelo temporal (alerta temprana) — `temporal_rf.joblib`
- **Algoritmo:** RandomForestClassifier (n_estimators=100, max_depth=10, seed=42).
- **Umbral de decisión:** **{UMBRAL_T}** (calibrado por MCC en CV temporal del train; no en el test).
- **Desempeño out-of-sample (test 2019-2020):** Recall {mt['recall']:.2f} · Precision {mt['precision']:.2f} · F2 {mt['f2']:.2f} · MCC {mt['mcc']:.3f} · AUC-PR {mt['auc_pr']:.3f}.
- **Uso:**
  ```python
  import joblib, numpy as np
  b = joblib.load("temporal_rf.joblib")
  # X: DataFrame con columnas = b["cols"] (numericas b["num"] + OHE de litologia)
  proba = b["model"].predict_proba(X[b["cols"]].values)[:,1]
  alerta = proba >= b["umbral"]
  ```

## 2. Modelo de susceptibilidad (mapa estatico) — `clasificacion_susc.joblib`
- **Algoritmo:** GradientBoostingClassifier (seed=42), sin balanceo.
- **Entrenado en:** `gold_susc_buffer` (corredor de quebradas: buffer 500 m + dist_drenaje ≤ 500 m).
- **Desempeño holdout 80/20 (seed=42):** AUC-PR {aucpr_s:.3f} · MCC {m05['mcc']:.3f} · Precision {m05['precision']:.2f}.
- Predice susceptibilidad **dentro del corredor de quebradas**, no en todo Lima Este.

## 3. Mapa — `susceptibilidad_quebradas.geojson`
- FeatureCollection de **{len(feats)} celdas** (puntos lat/lon, CRS84).
- Propiedades por celda: `susceptibilidad` (0-1), `is_huaico` (0/1 historico), `dist_drenaje_m`.

## Notas
- AUC-PR/AUC-ROC no dependen del umbral; recall/precision/f2/mcc del temporal son al umbral 0.07.
- El test temporal 2019-2020 tiene ~46% de positivos (no es la tasa real) → precision optimista.
- Reentrenables con `export_modelos.py` desde las tablas `gold_*` (PySpark local).
"""
open(os.path.join(OUT,"README.md"),"w",encoding="utf-8").write(readme)
print("  README.md OK")
print("\nEXPORT OK ->", OUT)
