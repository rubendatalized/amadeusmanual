import requests
import re
import json
import pandas as pd 
import logging
import string
from .datefunctions import Calendario
from .redshift import RS_Database
import gc
import pendulum
import time

# set up logging
logging.basicConfig(format='[%(levelname)s][%(asctime)s]: %(message)s')
logger = logging.getLogger()
logger.setLevel(logging.INFO)

#CHANGE COOKIE HERE, CHANGE BODIES IN EACH  GET_DATA FUNCTION
def create_requests_headers(cookie : str):
    return {
    "accept": "*/*",
    "accept-language": "es-ES,es;q=0.9",
    "content-type": "application/x-www-form-urlencoded; charset=UTF-8",
    "sec-ch-ua": "\"Google Chrome\";v=\"125\", \"Chromium\";v=\"125\", \"Not.A/Brand\";v=\"24\"",
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"Windows\"",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-origin",
    "x-requested-with": "XMLHttpRequest",
    "cookie": cookie,
    "Referer": "https://www.booking9.sellingplatformconnect.amadeus.com/app_sell2.0/apf/init/login?SITE=LOGINURL&LANGUAGE=ES&e=j&OFC=SCLJA1200",
    "Referrer-Policy": "origin-when-cross-origin"
}

#Datasets vacíos como función para reducir tamaño del init
def create_agency_dataset():
    return {
            'OfficeID':[],
            'IATA8':[],
            'IATAType':[],
            'CommercialName':[],
            'Country':[],
            'CountryCode':[],
            'NationalID':[],
            'NatIDComp':[],
            'Address':[],
            'Phone':[],
            'VersionDate':[]
            }

def create_tarifa_dataset():
    return {
        'ln':[],
        'carrier_code':[],
        'rtmarket':[],
        'fare_basis':[],
        'ow':[],
        'currency':[],
        'rt':[],
        'b':[],
        'pen':[],
        'dates':[],
        'days':[],
        'ap':[],
        'minimum':[],
        'maximum':[],
        'r':[],
        'code_used':[],
        'ConsultedDate':[],
        'VersionDate':[]
    }

def create_timetable_dataset():
    return {
        'CarrierCode':[],
        'RTMarket':[],
        'FlightNumber':[],
        'WeekDay':[],
        'DepartureStation':[],
        'ArrivalStation':[],
        'IniHour':[],
        'FinHour':[],
        'Conection':[],
        'ValidFrom':[],
        'ValidUntil':[],
        'Material':[],
        'Duration':[],
        'code_used':[],
        'ConsultedWeek':[],
        'VersionDate':[]
    }

def create_schedule_dataset():
    a_to_u = string.ascii_uppercase.split("V")[0]
    dataset = {
        'CarrierCode':[],
        'RTMarket':[],
        'FlightNumber':[],
        'DepartureStation':[],
        'ArrivalStation':[],
        'IniHour':[],
        'FinHour':[],
        'Cabin/Material':[],
        'Duration':[]
    }

    for letter in a_to_u:
        dataset[letter] = []
    
    dataset['ConsultedDate']=[]
    dataset['VersionDate'] = []
    dataset['CodeUsed'] = []
    return dataset

def create_cuit_cuil_dataset():
    return {
            'recordlocator':[],
            'recordcode':[],
            'bookingdate_amadeus':[],
            'command':[],
            'identifier':[],
            'cuit_cuil':[],
            'number':[],
            'other':[],
            'code_used':[],
            'comment':[],
            'versionDate':[],
            }

def progress_bar(progress,total):
    percent = 100 * (progress / float(total))
    bar = '█'* int(percent) + '-'*(100-int(percent))
    print(f"\r|{bar}| {percent:.2f}%",end="\r")

class Amadeus:

    JSESSIONID = "%22%7D%5D%2C%22jSessionId%22%3A%2252WA68mRgCBEC0_JDefEHEUiqNaj9N99BkvmJy6t!1717426156084%22%2C%22contextId%22%3A%222bbdeb6d9ff587a1bedbe7e5fb32ba8a9a80c94bd378d3f44a962ed3fda10d85%22%2C%22userId%22%3A%22CHIDALGO%22%2C%22organization%22%3A%22JA%22%2C%22officeId%22%3A%22SCLJA1200%22%7D"

    def __init__(self,output_path,cookie,url):
        self.output_path = output_path
        self.post_url = url
        self.headers = create_requests_headers(cookie) #Remember to change cookie
        self.dataset_agencias = create_agency_dataset()
        self.dataset_tarifas = create_tarifa_dataset()
        self.dataset_timetable = create_timetable_dataset()
        self.dataset_schedule = create_schedule_dataset()
        self.dataset_cuit_cuil = create_cuit_cuil_dataset()
        self.calendario = Calendario()
        self.version_date = self.calendario.today_datetime()
        self.redshift = RS_Database()

    ##### GENERAL #####

    #Función para obtener data de más páginas
    def move_down(self,codigo):
        body_movedown = f"data=%7B%22gds%22%3A%22AMADEUS%22%2C%22isStatelessCloneRequired%22%3Afalse%2C%22tasks%22%3A%5B%7B%22type%22%3A%22CRY3270%22%2C%22command%22%3A%7B%22command%22%3A%7B%22action%22%3A%22ENTER%22%2C%22screenState%22%3A%22%3EMD%22%7D%2C%22prohibitedList%22%3A%22SITE_JCPCRYPTIC_PROHIBITED_COMMANDS_LIST_2%22%7D%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22ACT%22%2C%22actionType%22%3A%22speedmode.SpeedModeAction%22%2C%22args%22%3A%7B%22argsType%22%3A%22speedmode.SpeedModeActionArgs%22%2C%22obj%22%3A%7B%7D%7D%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22pnr.PnrParser%22%7D%5D%7D"

        response = requests.post(
            self.post_url,
            headers=self.headers,
            #This has to be manually modified
            data=body_movedown
        )
        move_down = response.json()
        try:
            return move_down['model']['output']['crypticResponse']['response']
        except Exception as e:
            logger.info("Error Retrieving Another Page "+codigo)
            logger.info(f'>>> ERROR \n\t{e}')
            return -1
    
    def how_many_pages_left(self,text):
        pages_re = re.search("PAGE.*\d{1,}\/.*\d{1,}",text).group()
        pages_re = " ".join(pages_re.strip("PAGE").split()) #normalizar espacios
        pages_re = pages_re.split("/") #1/X 
        return int(pages_re[-1])-int(pages_re[0]) #X-1 Move Downs

    ##### AGENCIAS #####

    #Pentaho genera este archivo txt y de ahi se obtienen las agencias a insertar
    def get_codigos_agencias(self):
        logger.info("Generating Agencies List")
        agencias,new_last_date = self.redshift.agency_list()
        return agencias,new_last_date

    #Consulta a Portal Amadeus data agencias
    def get_data_agencia(self,codigo):

        #This has to be manually modified
        body_agencia = f"data=%7B%22gds%22%3A%22AMADEUS%22%2C%22isStatelessCloneRequired%22%3Afalse%2C%22tasks%22%3A%5B%7B%22type%22%3A%22CRY3270%22%2C%22command%22%3A%7B%22command%22%3A%7B%22action%22%3A%22ENTER%22%2C%22screenState%22%3A%22%3Epv%2F{codigo}%22%7D%2C%22prohibitedList%22%3A%22SITE_JCPCRYPTIC_PROHIBITED_COMMANDS_LIST_2%22%7D%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22pnr.PnrParser%22%7D%5D%7D"
        #f"data=%7B%22gds%22%3A%22AMADEUS%22%2C%22isStatelessCloneRequired%22%3Afalse%2C%22tasks%22%3A%5B%7B%22type%22%3A%22CRY3270%22%2C%22command%22%3A%7B%22command%22%3A%7B%22action%22%3A%22ENTER%22%2C%22screenState%22%3A%22%3EPV%2F{codigo}%22%7D%2C%22prohibitedList%22%3A%22SITE_JCPCRYPTIC_PROHIBITED_COMMANDS_LIST_2%22%7D%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22pnr.PnrParser{self.JSESSIONID}" PREVIO
        
        response = requests.post(
            self.post_url,
            headers=self.headers,
            
            data=body_agencia
        )
        try:
            agencia = response.json()
            return agencia['model']['output']['crypticResponse']['response']
        except Exception as e:
            logger.info("Error agency "+codigo)
            logger.info(f'>>> ERROR \n\t{e}')
            return -1

    #Procesar Data Agencias
    @staticmethod
    def extract_agency_data(text):
        office_name = re.search("OFFICE NAME.*",text).group() #linea con office ID
        national_id = re.search("NATIONAL SYSTEM OFFICE ID.*",text).group() #linea con National ID
        country_code = re.search("COUNTRY CODE.*",text).group() #linea con country code
        country_name = re.search("COUNTRY NAME.*",text).group() #linea con country name
        numero_iata = re.search("IATA NUMBER.*",text).group() #linea con iata number
        address = re.search("ADDRESS 1.*",text).group() #linea con address 1
        phone = re.search("PHONE PRIMARY.*",text).group() #linea con phone

        #muchos espacios, se estandariza y se separa
        office_name = " ".join(office_name.split()).split(" - ")[1] #viene listo
        national_id = " ".join(national_id.split()).split(" - ")[1] #viene listo
        country_code = " ".join(country_code.split()).split(" - ")[1] #viene listo
        country_name = " ".join(country_name.split()).split(" - ")[1] #viene listo
        address = " ".join(address.split()).split(" - ")[1] #viene listo
        phone = " ".join(phone.split()).split(" - ")[1] #viene listo

        #procesar iata_number
        numero_iata = " ".join(numero_iata.split()).split(" - ") 
        iata_number = numero_iata[1]
        try:
            iata_tipo = numero_iata[2] 
        except:
            iata_tipo = None
        
        return office_name,national_id,iata_number,iata_tipo,country_name,country_code,address,phone

    #Actualizar Dataset de Agencias
    def update_data_agencias(self,office_id,office_name,national_id,iata_number,iata_tipo,country_name,country_code,address,phone):
        self.dataset_agencias['OfficeID'].append(office_id.strip())
        self.dataset_agencias['IATA8'].append(iata_number.strip())
        self.dataset_agencias['IATAType'].append(iata_tipo)
        self.dataset_agencias["CommercialName"].append(office_name)
        self.dataset_agencias['Country'].append(country_name)
        self.dataset_agencias['Address'].append(address)
        self.dataset_agencias['Phone'].append(phone)
        self.dataset_agencias['CountryCode'].append(country_code)
        self.dataset_agencias['NationalID'].append(national_id)
        self.dataset_agencias["NatIDComp"].append(national_id.split("/")[0])
        self.dataset_agencias['VersionDate'].append(self.version_date)
        
    #Obtener información de Agencias de la web
    def get_agencias_from_web(self):
        lista_de_codigos,new_last_date = self.get_codigos_agencias()
        logger.info("Fetching Agency Data")
        progreso = 0 
        failures = 0
        casos = len(lista_de_codigos)
        progress_bar(progreso,casos)
        for office_id in lista_de_codigos:
            raw_data = self.get_data_agencia(office_id)
            if raw_data != -1:
                try:
                    off_name,nat_id,iata_number,iata_tipo,c_name,c_code,adress,phone = self.extract_agency_data(raw_data)
                    self.update_data_agencias(office_id,off_name,nat_id,iata_number,iata_tipo,c_name,c_code,adress,phone)
                except Exception as e:
                    print(f"Error in agencia {office_id}\n{e}")
            else:
                failures +=1
            progreso +=1
            progress_bar(progreso,casos)
        self.agencias_to_csv()
        self.redshift.update_last_date(new_last_date)
        return failures,casos
    
    ##### TARIFAS #####

    #Generador de codigos a consultar
    def get_codigos_tarifas(self,weeks=24):
        #Formato es FQD(RUTA)/(Fecha)/(Aerolinea)
        logger.info("Generating Tarif Codes")
        rutas,carriers = self.redshift.rtmarket_adir()
        days = [self.calendario.tomorrow(self.calendario.today())]
        return rutas,carriers,days

        
    #Consulta a Portal Amadeus data tarifas
    def get_data_tarifa(self,codigo,fecha,aja):
        
        body_tarifa = f"data=%7B%22gds%22%3A%22AMADEUS%22%2C%22isStatelessCloneRequired%22%3Afalse%2C%22tasks%22%3A%5B%7B%22type%22%3A%22CRY3270%22%2C%22command%22%3A%7B%22command%22%3A%7B%22action%22%3A%22ENTER%22%2C%22screenState%22%3A%22)%3E{codigo}%2F{fecha}%2F{aja}%22%7D%2C%22prohibitedList%22%3A%22SITE_JCPCRYPTIC_PROHIBITED_COMMANDS_LIST_2%22%7D%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22pnr.PnrParser%22%7D%5D%7D"

        response = requests.post(
            self.post_url,
            headers=self.headers,
            #This has to be manually modified
            data=body_tarifa
        )
        try:
            tarifa = response.json()
            first_page = tarifa['model']['output']['crypticResponse']['response']
            if "NO FARE ON" in first_page:
                with open("nofareonroute.txt","a") as f:
                    f.write(f"{codigo}/{fecha}/{aja} Ruta:{codigo[3:]} Carrier:{aja[-2:]}\n")
                return "NO"
            pages_left = self.how_many_pages_left(first_page) #All pages have PAGE Y/X (X total pages)
            all_pages = [first_page]
            if pages_left > 0:
                for i in range(pages_left):
                    p = self.move_down(codigo)
                    if p == -1:
                        continue
                    all_pages.append(p)
            return all_pages
        except Exception as e:
            logger.info(f"Error tarif {codigo}/{fecha}/{aja}")
            logger.info(f'>>> ERROR \n\t{e}')
            return -1

    #Procesa páginas de tarifas
    def tarifa_process(self,texto,codigo,carrier,ruta,con_date):
        try:
            currency = re.search("BASIS\s+OW\s+\w+",texto).group()
        except Exception as e: 
            print(f"Error in code {codigo} Wrong pattern detected. Ignoring page.")
            print("Exception is",e)
            return
        if currency:
            currency = currency.split(" ")[-1]
        else:
            currency = ""

        lines_needed = texto.split("MIN MAX R")[1].split(">")[0]
        lines = re.findall("(.*)\n",lines_needed)
        for l in lines:
            l = l.replace("*"," ")
            if len(l) > 0:
                try:
                    ln,fb,ow,rt,b,pen,dates,days,ap,mmin,mmax,r =" ".join(l.split()).split()#estandarización de espacios
                    self.update_data_tarifas(ln,fb,ow,rt,b,pen,dates,days,ap,mmin,mmax,r,codigo,carrier,ruta,currency,con_date)
                except:
                    print(f"Line with wrong input at {codigo}. Will be ignored")


    #Actualizar dataset tarifas
    def update_data_tarifas(self,ln,fb,ow,rt,b,pen,dates,days,ap,mmin,mmax,r,code,carrier,ruta,currency,con_date):
        self.dataset_tarifas['ln'].append(ln)
        self.dataset_tarifas['carrier_code'].append(carrier)
        self.dataset_tarifas['rtmarket'].append(ruta)
        self.dataset_tarifas['fare_basis'].append(fb)
        self.dataset_tarifas['ow'].append(ow)
        self.dataset_tarifas['currency'].append(currency)
        self.dataset_tarifas['rt'].append(rt)
        self.dataset_tarifas['b'].append(b)
        self.dataset_tarifas['pen'].append(pen)
        self.dataset_tarifas['dates'].append(dates)
        self.dataset_tarifas['days'].append(days)
        self.dataset_tarifas['ap'].append(ap)
        self.dataset_tarifas['minimum'].append(mmin)
        self.dataset_tarifas['maximum'].append(mmax)
        self.dataset_tarifas['r'].append(r)
        self.dataset_tarifas['code_used'].append(code)
        self.dataset_tarifas['VersionDate'].append(self.version_date)
        self.dataset_tarifas['ConsultedDate'].append(con_date)

    #Función principal para recuperar tarifas
    def get_tarifas_from_web(self,weeks=24):
        #Formato es FQD(RUTA)/(Fecha)/(Aerolinea)
        #Reset nofareonroute file with each scrapping
        with open("nofareonroute.txt","w") as f:
            pass
        rutas,carriers,days = self.get_codigos_tarifas(weeks)

        logger.info("Fetching Tarif Data")
        progreso = 0
        failures = 0
        casos = len(rutas)
        progress_bar(progreso,casos)
        for r,c in zip(rutas,carriers):
            progreso +=1
            progress_bar(progreso,casos)
            for d in days:
                f_date = self.calendario.format_date(d)
                raw_data = self.get_data_tarifa(f"FQD{r}",f_date,f"A{c}")
                if raw_data == "NO":
                    continue
                elif raw_data == -1:
                    failures +=1
                    continue
                for pagina in raw_data:
                    self.tarifa_process(pagina,f"FQD{r}/{f_date}/A{c}",c,r,d)


        
        self.tarifas_to_csv()
        return failures,casos
    
    ##### SCHEDULES #####

    def get_codigos_schedule(self,weeks=24):
        #Formato es SN1A(Fecha)(Ruta)/(Aerolinea)
        logger.info("Generating Schedule Codes")
        rutas, carriers = self.redshift.rtmarket_dir()
        days = self.calendario.next_n_months_daily(weeks)
        return rutas,carriers,days

    
    def get_data_schedule(self,codigo,aja,max_retries=5,retry_wait=10):

        body_schedule = f"data=%7B%22gds%22%3A%22AMADEUS%22%2C%22isStatelessCloneRequired%22%3Afalse%2C%22tasks%22%3A%5B%7B%22type%22%3A%22CRY3270%22%2C%22command%22%3A%7B%22command%22%3A%7B%22action%22%3A%22ENTER%22%2C%22screenState%22%3A%22%3E{codigo}%2F{aja}%22%7D%2C%22prohibitedList%22%3A%22SITE_JCPCRYPTIC_PROHIBITED_COMMANDS_LIST_2%22%7D%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22ACT%22%2C%22actionType%22%3A%22speedmode.SpeedModeAction%22%2C%22args%22%3A%7B%22argsType%22%3A%22speedmode.SpeedModeActionArgs%22%2C%22obj%22%3A%7B%7D%7D%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22pnr.PnrParser%22%7D%5D%7D"

        for attempt in range(max_retries):
            try:
                response = requests.post(
                    self.post_url,
                    headers=self.headers,
                    #This has to be manually modified
                    data=body_schedule
                )
                break
            except requests.exceptions.ConnectionError as e:
                logger.warning(f"Connection error on {codigo} (attempt {attempt+1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(retry_wait)
                else:
                    logger.error(f"All retries exhausted for {codigo}")
                    return -1

        try:
            schedule = response.json()
            return schedule['model']['output']['crypticResponse']['response']

        except Exception as e:
            logger.info("Error Schedule "+codigo)
            logger.info(f'>>> ERROR in Schedule \n\t{e}')
            return -1

    def schedule_process(self,text,con_date,ruta,codigo_usado):     
        valid_lines = re.findall("\w{1,}\s*\d{3,4}\s*A[0-9S]\s.*\n.*",text)
        for l in valid_lines:

            patron_terminal_1 = r'\b([A-Z]{3})\s*\d\s*([A-Z]{3})\b'
            replacement_1 = r'\1 \2'
            l = re.sub(patron_terminal_1,replacement_1,l)

            patron_terminal_2 = r'\b([A-Z]{3}\s+[A-Z]{3}\s+)\d(\b)'
            l = re.sub(patron_terminal_2, replacement_1, l)

            patron_terminal_3 = r'\b([A-Z]{3}\s+[A-Z]{3}\s+)A(\b)'
            l = re.sub(patron_terminal_3, replacement_1, l)

            carrierjoined = re.findall(r"[a-zA-Z]{2}\d{3,}",l)
            for c in carrierjoined:
                l = l.replace(c,c[:2]+" "+c[2:])
            errors = re.findall(r"\d{1,}\+\d{1,}",l)
            for e in errors:
                l = l.replace(e,e+" ")

            parts = l.split("\n")
            p1 = " ".join(parts[0].strip().split()).split()
            p2 = " ".join(parts[1].strip().split()).split()
            letters = p1[2:9]+p2
            carrier = p1[0]
            fnumber = p1[1]
            depart = p1[9].strip("/")
            arrival = p1[10]
            ini_hour = p1[11]
            fin_hour = p1[12]
            code = p1[13]
            try:
                duration = p1[14]
            except:
                duration = ""
            self.update_data_schedule(carrier,fnumber,depart,arrival,ini_hour,fin_hour,code,duration,letters,con_date,ruta,codigo_usado)
    
    def update_data_schedule(self,carrier,fnumber,depart,arrival,ini_hour,fin_hour,code,duration,letters,con_date,ruta,codigo_usado):
        self.dataset_schedule['CarrierCode'].append(carrier)
        self.dataset_schedule['RTMarket'].append(ruta)
        self.dataset_schedule['FlightNumber'].append(fnumber)
        self.dataset_schedule['DepartureStation'].append(depart)
        self.dataset_schedule['ArrivalStation'].append(arrival)
        self.dataset_schedule['IniHour'].append(ini_hour)
        self.dataset_schedule['FinHour'].append(fin_hour)
        self.dataset_schedule['Cabin/Material'].append(code)
        self.dataset_schedule['Duration'].append(duration)
        self.dataset_schedule['ConsultedDate'].append(con_date)
        self.dataset_schedule['VersionDate'].append(self.version_date)
        self.dataset_schedule['CodeUsed'].append(codigo_usado)

        for letter in letters:
            try:
                self.dataset_schedule[letter[0]].append(letter[1])
            except KeyError:
                continue
            except:
                self.dataset_schedule[letter[0]].append("")
        
    def get_schedule_from_web(self,weeks=24):
        rutas,carriers,days = self.get_codigos_schedule(weeks)
        logger.info("Fetching Schedule Data")
        progreso = 0
        failures = 0
        casos = len(rutas)*len(days)
        print("Tienes 10 segundos para apagar la VPN")
        time.sleep(10)
        progress_bar(progreso,casos)
        
        for r,c in zip(rutas,carriers):
            for d in days:
                try:
                    
                    f_date = self.calendario.format_date(d)
                    raw_data = self.get_data_schedule(f"SN1A{f_date}{r}",f"A{c}")
                    if raw_data == -1:
                        failures +=1
                        continue
                    self.schedule_process(raw_data,d,r,f"SN1A{f_date}{r}/A{c}")
                
                finally:
                    progreso +=1
                    progress_bar(progreso,casos)
        self.schedule_to_csv()
        return failures,casos

    ##### TIMETABLE: DEPRECATED #####

    def get_codigos_timetable(self,weeks=24):
        #Formato es TN(Fecha)(Ruta)/(Aerolinea)
        logger.info("Generating Timetable Codes")
        rutas,carriers = self.redshift.rtmarket_dir()
        weeks = self.calendario.next_n_months_daily(weeks)
        return rutas,carriers,weeks

    def get_data_timetable(self,codigo,aja):
        
        body_timetable = f"data=%7B%22gds%22%3A%22AMADEUS%22%2C%22isStatelessCloneRequired%22%3Afalse%2C%22tasks%22%3A%5B%7B%22type%22%3A%22CRY3270%22%2C%22command%22%3A%7B%22command%22%3A%7B%22action%22%3A%22ENTER%22%2C%22screenState%22%3A%22%3E{codigo}%2F{aja}%22%7D%2C%22prohibitedList%22%3A%22SITE_JCPCRYPTIC_PROHIBITED_COMMANDS_LIST_2%22%7D%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22pnr.PnrParser%22%7D%5D%2C%22{self.body_change}%22%3A%22CHIDALGO%22%2C%22organization%22%3A%22JA%22%2C%22officeId%22%3A%22SCLJA1200%22%7D"
        
        response = requests.post(
            self.post_url,
            headers=self.headers,
            #This has to be manually modified
            data=body_timetable
        )
        
        try:
            timetable = response.json()
            first_page = timetable['model']['output']['crypticResponse']['response']
            all_pages = [first_page]
            while True: #No END indicator, only when "NO MORE FLIGHTS" appears
                next_page = self.move_down(codigo)
                if next_page == -1:
                    break
                all_pages.append(next_page)
                if "NO MORE FLIGHTS" in next_page:
                    break
            return all_pages
        except Exception as e:
            logger.info("Error Timetable "+codigo)
            logger.info(f'>>> ERROR \n\t{e}')
            return -1 

    def timetable_process(self,text,codigo,con_week,ruta):

        lines = re.findall("(\w{2,}\s*\d{3}.*)\n",text)

        for l in lines:
            #Sometimes carriercode + flightnumber are not separated
            c = re.search(r"[a-zA-Z]{2}\d{3,}",l)
            if c is not None:
                c = c.group()
                l = l.replace(c,c[:2]+" "+c[2:])

            fields = " ".join(l.split()).split()
            try:
                if len(fields) == 12:
                    c1,c2,c3,c4,c5,c6,c7,c8,c9,c10,c11,c12 = fields
                else:
                    c1,c2,c3,c4,c5,c6,c7,c8,c9,c10,c11 = fields
                    c12 = ""
                self.update_data_timetable(c1,c2,c3,c4,c5,c6,c7,c8,c9,c10,c11,c12,codigo,con_week,ruta)
            except:
                #entradas no validas, no actualizan la tabla
                return     

    def update_data_timetable(self,c1,c2,c3,c4,c5,c6,c7,c8,c9,c10,c11,c12,codigo,con_week,ruta):
        self.dataset_timetable['CarrierCode'].append(c1)
        self.dataset_timetable['RTMarket'].append(ruta)
        self.dataset_timetable['FlightNumber'].append(c2)
        self.dataset_timetable['WeekDay'].append(c3)
        self.dataset_timetable['DepartureStation'].append(c4)
        self.dataset_timetable['ArrivalStation'].append(c5)
        self.dataset_timetable['IniHour'].append(c6)
        self.dataset_timetable['FinHour'].append(c7)
        self.dataset_timetable['Conection'].append(c8)
        self.dataset_timetable['ValidFrom'].append(c9)
        self.dataset_timetable['ValidUntil'].append(c10)
        self.dataset_timetable['Material'].append(c11)
        self.dataset_timetable['Duration'].append(c12)
        self.dataset_timetable['code_used'].append(codigo)
        self.dataset_timetable['ConsultedWeek'].append(con_week)
        self.dataset_timetable['VersionDate'].append(self.version_date)

    def get_timetable_from_web(self,weeks=24):
        rutas,carriers,weeks = self.get_codigos_timetable(weeks)
        logger.info("Fetching Timetable Data")
        progreso = 0
        casos = len(rutas)*len(weeks)
        failures = 0
        progress_bar(progreso,casos)
        for ruta,c in zip(rutas,carriers):

            for week in weeks:
                try:
                    f_week = self.calendario.format_date(week)
                    code = f"TN{f_week}{ruta}"
                    raw_data = self.get_data_timetable(code,f"A{c}")
                    if raw_data == -1:
                        failures +=1
                        continue
                    for pag in raw_data:
                        self.timetable_process(pag,code+"/A"+c,week,ruta)
                finally:
                    progreso +=1
                    progress_bar(progreso,casos)
        
        self.timetable_to_csv()
        return failures,casos
    
    ##### CUIT CUIL #####

    def get_codigos_cuitcuil(self):
        logger.info("Generating PNRs list")
        pnrs,recordcodes,ldate = self.redshift.pnrs_list()
        return pnrs,recordcodes,ldate

    def get_codigos_cuitcuil_local(self):
        '''
        #Version datos que vienen de la query 
        archivo = pd.read_csv("data/PNRsAbrilInterGDS.csv")
        #si
        recordlocators = []
        recordcodes = []
        for pnr,rcode in zip(archivo.RecordLocator,archivo.RecordCode):
            recordlocators.append(pnr)
            recordcodes.append(rcode)
        print("Total PNRs",len(recordlocators),len(recordcodes))
        return recordlocators,recordcodes,'2023-04-29'
        '''

        #txt de pnrs_sheryl 
        rcodes = []
        with open("data/sheryl_abril.txt","r") as f:
            for linea in f:
                linea = linea.strip()
                rcodes.append(linea)
        return rcodes,rcodes,'2023-04-30'

    def get_data_cuitcuil(self,recordcode):

        body_cuitcuil = f"data=%7B%22gds%22%3A%22AMADEUS%22%2C%22isStatelessCloneRequired%22%3Afalse%2C%22tasks%22%3A%5B%7B%22type%22%3A%22CRY3270%22%2C%22command%22%3A%7B%22command%22%3A%7B%22action%22%3A%22ENTER%22%2C%22screenState%22%3A%22%3ERT{recordcode}%22%7D%2C%22prohibitedList%22%3A%22SITE_JCPCRYPTIC_PROHIBITED_COMMANDS_LIST_2%22%7D%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22pnr.PnrParser%22%7D%5D%7D"
                        #"data=%7B%22gds%22%3A%22AMADEUS%22%2C%22isStatelessCloneRequired%22%3Afalse%2C%22tasks%22%3A%5B%7B%22type%22%3A%22CRY3270%22%2C%22command%22%3A%7B%22command%22%3A%7B%22action%22%3A%22ENTER%22%2C%22screenState%22%3A%22%3ERT{recordcode}%22%7D%2C%22prohibitedList%22%3A%22SITE_JCPCRYPTIC_PROHIBITED_COMMANDS_LIST_2%22%7D%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22screens.ScreenTypeParser%22%7D%2C%7B%22type%22%3A%22PAR%22%2C%22parserType%22%3A%22pnr.PnrParser%22%7D%5D%7D"
        response = requests.post(
            self.post_url,
            headers=self.headers,
            #This has to be manually modified
            data=body_cuitcuil
        )
        try:
            cuitcuil = response.json()
            first_page = cuitcuil['model']['output']['crypticResponse']['response']
            all_pages = [first_page]
            next_page = self.move_down(recordcode)
            while first_page != next_page: #MD returns same page if there are no more left
                all_pages.append(next_page)
                first_page = next_page 
                next_page = self.move_down(recordcode)
            return all_pages
        except Exception as e:
            logger.info(f"Error recordcode {recordcode}")
            logger.info(f'>>> Error \n\t{e}')
            return -1
    
    def cuitcuil_process(self,pnr,recordcode,amadeus_pages,codeused):
        date_match = re.search(" (\d+[a-zA-Z]{3}\d+)",amadeus_pages[0])
        bookingdate = date_match.group() if date_match else None
        if bookingdate:
            bookingdate = self.calendario.capitalize_between_number(bookingdate.strip())
            results = []
            for p in amadeus_pages:
                matching = re.findall("\bFS.*",p)
                if len(matching) > 0:
                    print("Hay match")
                    for m in matching:
                        print(m,recordcode)
                #r = re.findall("(FS) (\w+)/([a-zA-Z]+)(\d+)/(.*)",p)
                #r = re.findall("(FS)(.*/*)(CUIL|CUIT|CDI)(\d+)/(.*)",p)
                r = re.findall("(FS)(.*/*)(CUIL|CUIT|CDI)(\d+)(/*.*)",p)
                for t in r:
                    results.append(t)
            if len(results) == 0:
                self.update_data_cuitcuil(pnr,recordcode,bookingdate,None,None,None,None,None,codeused,comment='NOT FOUND')
            else:
                for com,id,cc,number,other in results:
                    self.update_data_cuitcuil(pnr,recordcode,bookingdate,com,id,cc,number,other,codeused,comment='CUIT CUIL FOUND')
        else:
            comment = amadeus_pages[0][:50].replace("\n","").strip().strip(">")
            self.update_data_cuitcuil(pnr,recordcode,None,None,None,None,None,None,codeused,comment)
    
    def update_data_cuitcuil(self,pnr,recordcode,bookingdate,command,identifier,cuitcuil,number,other,code_used,comment):
        
            self.dataset_cuit_cuil['recordlocator'].append(pnr)
            self.dataset_cuit_cuil['recordcode'].append(recordcode)
            self.dataset_cuit_cuil['bookingdate_amadeus'].append(bookingdate)
            self.dataset_cuit_cuil['command'].append(command)
            self.dataset_cuit_cuil['identifier'].append(identifier)
            self.dataset_cuit_cuil['cuit_cuil'].append(cuitcuil)
            self.dataset_cuit_cuil['number'].append(number)
            self.dataset_cuit_cuil['other'].append(other)
            self.dataset_cuit_cuil['code_used'].append(code_used)
            self.dataset_cuit_cuil['comment'].append(comment)
            self.dataset_cuit_cuil['versionDate'].append(self.version_date)
            


    def get_cuitcuil_from_web(self):
        #pnrs,recordcodes,ldate = self.get_codigos_cuitcuil()
        pnrs,recordcodes,ldate = self.get_codigos_cuitcuil_local()
        logger.info("Fetching Cuit Cuil Data")
        progreso = 0
        failures = 0 
        # DELETE AFTER 
        #with open("data/CUITCUILPNRS.txt","r") as rfile:
        #    recordcodes = [x.strip() for x in rfile]
        #    pnrs = recordcodes
        #------
        casos = len(recordcodes)
        print(f"Downloading {casos} PNRs")
        progress_bar(progreso,casos)
        for pnr,record in zip(pnrs,recordcodes):
            codeused = f"RT{record}"
            pages = self.get_data_cuitcuil(record)
            if pages != -1:
                self.cuitcuil_process(pnr,record,pages,codeused)
            else: 
                failures +=1
            progreso +=1
            progress_bar(progreso,casos)
        
        self.cuitcuil_to_csv()
        self.redshift.update_pnr_last_date(ldate)
        return failures,casos

        #recordcode = "47U7YH"
        #pnr = "O55Q3P"
        #codeused = f"RT{recordcode}"
        #pages = self.get_data_cuitcuil("47U7YH")
        #print("Pages: ",len(pages))
        #self.cuitcuil_process(pnr,recordcode,pages,codeused)


    ##### DATA TO CSV #####

    def agencias_to_csv(self):
        #PV -> Agency
        logger.info("Generating Agency CSV")
        datos_agencia = pd.DataFrame.from_dict(self.dataset_agencias)
        datos_agencia.to_csv(self.output_path+"agencias.csv",index=False)
        del self.dataset_agencias
        gc.collect()

    def tarifas_to_csv(self):
        #FQD -> Tarifas
        logger.info("Generating Tarif CSV")
        datos_tarifas = pd.DataFrame.from_dict(self.dataset_tarifas)
        datos_tarifas.drop(columns=['ln'],inplace=True)
        datos_tarifas.to_csv(self.output_path+"tarifas.csv",index=False)
        del self.dataset_tarifas
        gc.collect()
    
    def schedule_to_csv(self):
        #SN1A -> Schedules
        logger.info("Generating Schedule CSV")
        datos_schedule = pd.DataFrame.from_dict(self.dataset_schedule)
        datos_schedule.to_csv(self.output_path+"schedules.csv",index=False)
        del self.dataset_schedule
        gc.collect()
        
    def timetable_to_csv(self):
        #TN -> Timetable
        logger.info("Generating Timetable CSV")
        datos_timetables = pd.DataFrame.from_dict(self.dataset_timetable)
        datos_timetables.to_csv(self.output_path+"timetable.csv",index=False)
        del self.dataset_timetable
        gc.collect()

    def cuitcuil_to_csv(self):
        #RT -> Cuit Cuil
        logger.info("Generating Cuit Cuilt CSV")
        datos_cuitcuil = pd.DataFrame.from_dict(self.dataset_cuit_cuil)
        datos_cuitcuil.drop_duplicates(inplace=True)
        datos_cuitcuil.to_csv(self.output_path+"cuitcuil.csv",index=False)
        del self.dataset_cuit_cuil
        gc.collect()