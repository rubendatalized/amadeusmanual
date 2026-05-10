from src.amadeus import Amadeus
from src.botos3 import Botos3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILE = os.path.join(
    BASE_DIR, 'data', 'data_')


def main(modo='agencia'):
    
    cookie = "lss_loc_id=CCF1E9E6008AE7F2172252999A9CB14A69534E29B045210251328B60F66DEFC1; um_jst=C478F4DF6F6C315DFB76A4ADCE30FC984AD463CA42EB1E9CC6E93C1D8ADE37E1; 40be06a0ea8d83d0896cad46eff0a55b=959f8c040757103718ddd04564ff694d; 48e0edcde36adf9eb7bf29c3cfb2613d=2e775492048da81bd42cb1e93f89068f; 2519608f7ce4c5f9745110b1f3eaaba7=ebe915e9b0a3783f275fdc445dc54252; a8fb69fd686b2c2e845c48898296cbcd=f86dd0089d35f5e43dcaaacebfc33992; 4f5566dae00c0cef1d68bcd0865a70bf=c58ab81298db6f277ca0074df41516e4; prxCookie=!rsR+MgdKCSd2fqercnU7WvejQKsgJU3IKMIS5u25dhybUbWleCkW5DPB28eIpIVgCErdEhvz/V+AXPQ="
    url = "https://www.booking9.sellingplatformconnect.amadeus.com/app_sell2.0/apfplus/modules/cryptic/cryptic;jsessionid=ag9CwmWZPOi0lTIRBTdKk-ODRnI2dm5KUCUpsVyS!1777474418681?LANGUAGE=ES&SITE=K0BGK0BG"
    amadeus = Amadeus(OUTPUT_FILE,cookie,url)
    s3 = Botos3()
    
    #Steps: scrap, upload to s3, s3 to Redshift
    if modo.lower() == 'agencia':
        fail,total = amadeus.get_agencias_from_web()
        print("Uploading data to Redshift")
        s3.upload_file('data/data_agencias.csv','data_agencias.csv')
        amadeus.redshift.upload_agencias()
        print("Copying to ODS")
        amadeus.redshift.copy_redshift_to_ods()

    #timetable is deprecated atm
    elif modo.lower() == 'timetable':
        return
        fail,total = amadeus.get_timetable_from_web(weeks=4)
        s3.upload_file('data/data_timetable.csv','data_timetable.csv')
        amadeus.redshift.upload_timetable()

    elif modo.lower() == 'schedule':
        fail,total = amadeus.get_schedule_from_web(weeks=10) #14
        s3.upload_file('data/data_schedules.csv','data_schedules.csv')
        amadeus.redshift.upload_schedules()

    elif modo.lower() == 'tarifa':
        fail,total = amadeus.get_tarifas_from_web()
        s3.upload_file('data/data_tarifas.csv','data_tarifas.csv')
        amadeus.redshift.upload_tarifas()
    
    elif modo.lower() == 'cuitcuil':
        amadeus.get_cuitcuil_from_web()
        s3.upload_file('data/data_cuitcuil.csv','data_cuitcuil.csv')
        amadeus.redshift.upload_cuitcuil()

    else:
        print("Scrapping Mode Unrecognized")
        
    
    #Close connection to Redshift
    amadeus.redshift.close()
    
    print("Processing done")
    return True

if __name__ == "__main__":
    #main("agencia") #piola -> descargar 5 minutos -> subir a Redshift y ODS se demora 30 minuto. Lo hago al final
    main("tarifa") #cortito -> 20 minutos
    # main("schedule") #itinerarios, el que mas miran -> 3-4 horas y hay que estar pendiente -> Si se cae la conexion correr: pipenv run python manualupload.py

    #ETL
    #1 - Pentaho el Job AmadeusMigraciones
    #2 - dbt -> pipenv run dbt run --select amadeus
    #3 - PBI 

'''
Repetidamente el error "cryptic response" 
--Volver a correr el scrapper
''' 