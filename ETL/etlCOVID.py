import pandas as pd
from sqlalchemy import create_engine
import os
from dotenv import load_dotenv
from pathlib import Path

# Charger les variables d'environnement
env_path = Path(__file__).resolve().parent.parent / '.env'

load_dotenv(dotenv_path=env_path)


def run_etl():

    print(f"Tentative de lecture du .env ici : {env_path}")

    # 1. Connexion à PostgreSQL
    conn_uri = f"postgresql://{os.getenv('DW_USER')}:{os.getenv('DW_PASS')}@{os.getenv('DW_HOST')}:{os.getenv('DW_PORT')}/{os.getenv('DW_NAME')}"
    engine = create_engine(conn_uri)
    
    print("🚀 Chargement des données...")
    df = pd.read_csv('./../covidData/full_grouped.csv')
    df['Date'] = pd.to_datetime(df['Date'])

    # --- ÉTAPE 1 : Remplissage DIM_PAYS ---
    print("🌍 Traitement de la Dimension Géographie...")
    dim_pays = df[['Country/Region', 'WHO Region']].drop_duplicates().reset_index(drop=True)
    dim_pays.columns = ['nom_pays', 'region_oms']
    # On utilise 'append' car les tables ont été créées par le SQL
    dim_pays.to_sql('dim_pays', engine, if_exists='append', index=False)

    # --- ÉTAPE 2 : Remplissage DIM_TEMPS ---
    print("📅 Traitement de la Dimension Temps...")
    dim_temps = pd.DataFrame()
    dim_temps['jour'] = df['Date'].dt.date
    dim_temps['mois'] = df['Date'].dt.month
    dim_temps['annee'] = df['Date'].dt.year
    dim_temps['trimestre'] = df['Date'].dt.quarter
    dim_temps = dim_temps.drop_duplicates().reset_index(drop=True)
    dim_temps.to_sql('dim_temps', engine, if_exists='append', index=False)

    # --- ÉTAPE 3 : Remplissage FACT_COVID ---
    print("📊 Préparation de la Table de Faits (Matching IDs)...")
    
    # On récupère les IDs auto-générés par Postgres pour faire la jointure
    db_pays = pd.read_sql('SELECT id_geo, nom_pays FROM dim_pays', engine)
    db_temps = pd.read_sql('SELECT id_temps, jour FROM dim_temps', engine)

    # Jointure pour les Pays
    fact = df.merge(db_pays, left_on='Country/Region', right_on='nom_pays')
    
    # Jointure pour le Temps (on compare des objets 'date')
    fact['Date_only'] = fact['Date'].dt.date
    fact = fact.merge(db_temps, left_on='Date_only', right_on='jour')

    # Mapping final vers les colonnes SQL
    fact_final = fact[[
        'id_geo', 'id_temps', 'Confirmed', 'Deaths', 
        'Recovered', 'Active', 'New cases'
    ]]
    fact_final.columns = [
        'id_geo', 'id_temps', 'confirme', 'deces', 
        'gueris', 'actif', 'nouveaux_cas'
    ]

    print("📥 Insertion des faits dans PostgreSQL...")
    fact_final.to_sql('fact_covid', engine, if_exists='append', index=False)
    
    print("✅ ETL terminé ! Tes données sont prêtes pour Knowage.")

if __name__ == "__main__":
    run_etl()