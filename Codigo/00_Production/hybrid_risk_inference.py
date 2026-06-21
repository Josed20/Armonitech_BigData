import pandas as pd
import numpy as np

class HybridHuaicoSystem:
    def __init__(self, thresholds_path=None):
        self.th_spatial = 0.35
        self.th_temporal = 0.40
        
    def classify_spatial(self, p):
        if p < 0.20: return "Baja"
        elif p < 0.35: return "Media"
        elif p < 0.60: return "Alta"
        else: return "Muy Alta"
        
    def classify_temporal(self, p):
        if p < 0.15: return "Baja"
        elif p < 0.40: return "Media"
        elif p < 0.70: return "Alta"
        else: return "Muy Alta"
        
    def get_final_risk(self, s_level, t_level):
        matrix = {
            "Baja": {"Baja": "Bajo", "Media": "Bajo", "Alta": "Medio", "Muy Alta": "Alto"},
            "Media": {"Baja": "Bajo", "Media": "Medio", "Alta": "Alto", "Muy Alta": "Alto"},
            "Alta": {"Baja": "Medio", "Media": "Alto", "Alta": "Muy Alto", "Muy Alta": "Muy Alto"},
            "Muy Alta": {"Baja": "Alto", "Media": "Muy Alto", "Alta": "Muy Alto", "Muy Alta": "Muy Alto"}
        }
        return matrix[s_level][t_level]
        
    def predict(self, df_input):
        results = []
        for idx, row in df_input.iterrows():
            p_sp = row['p_xgboost']
            p_temp = row['p_bilstm']
            s_level = self.classify_spatial(p_sp)
            t_level = self.classify_temporal(p_temp)
            risk = self.get_final_risk(s_level, t_level)
            results.append({
                "celda_id": row.get('celda_id', f"cell_{idx}"),
                "susceptibilidad_espacial": s_level,
                "alerta_temporal": t_level,
                "riesgo_final": risk,
                "prob_espacial": round(p_sp, 4),
                "prob_temporal": round(p_temp, 4),
                "accion": self.get_action(risk)
            })
        return pd.DataFrame(results)

    def get_action(self, risk):
        actions = {
            "Bajo": "Monitoreo rutinario y reportes semanales.",
            "Medio": "Alerta Verde: Comunicación de prevención a comunidades y limpieza de cauces.",
            "Alto": "Alerta Amarilla: Alistamiento de centros de operaciones de emergencia.",
            "Muy Alto": "Alerta Roja: Orden de evacuación inmediata de quebradas activas."
        }
        return actions[risk]

if __name__ == '__main__':
    # Demo de uso
    df_demo = pd.DataFrame({
        'celda_id': ['Z1_Plana_Seca', 'Z2_Plana_Lluviosa', 'Z3_Quebrada_Seca', 'Z4_Quebrada_Lluviosa'],
        'p_xgboost': [0.10, 0.15, 0.65, 0.85],
        'p_bilstm':  [0.05, 0.75, 0.10, 0.88]
    })
    
    sistema = HybridHuaicoSystem()
    resultados = sistema.predict(df_demo)
    print("Demostración del Sistema Híbrido:")
    print(resultados.to_markdown(index=False))
