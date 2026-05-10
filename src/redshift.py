import redshift_connector as redshift
import json
import pyodbc
import psycopg2
import os
from datetime import datetime
'''
TO DO post-scrapping:
    Agencias:
        -delete agencias where officeid in agencias scrapeadas
        -bulk insert agencias scrapeadas -> utilities,gds
        -copy am_agency to ODS
    
    Timetable:
        -bulk insert timetable scrapped
    
    Schedule:
        -bulk insert schedule scrapped
    
    Tarifa:
        -bulk insert tarifa scrapped


-Migrate necessary data from ODS to Redshift.

'''

class RS_Database:

    def __init__(self):
        self.load_credentials()
        self.connect_to_db()

    def load_credentials(self):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        config_dir = os.path.join(base_dir, 'config')

        with open(os.path.join(config_dir, "redshift.json"), "r") as jf:
            self.credentials = json.load(jf)

        with open(os.path.join(config_dir, "ods.json"), 'r') as of:
            self.ods_credentials = json.load(of) 

    def connect_to_db(self):

        self.conn =psycopg2.connect(host=self.credentials['host'],
        dbname =self.credentials['database'],
        port = '5439',
        user = self.credentials['user'],
        password = self.credentials['passw'])
        '''
        self.conn = redshift.connect(
            host = self.credentials['host'],
            database = self.credentials['database'],
            user = self.credentials['user'],
            password = self.credentials['passw']
        )
        '''
        self.cur = self.conn.cursor()

    def close(self):
        self.cur.close()
        self.conn.close()

    #You must use explicit type casting in query
    # Returns 1 value
    def field(self,command, *values):
        self.cur.execute(command, tuple(values))
        fetch = self.cur.fetchone()
        if fetch is not None:
            return fetch[0]

    # Returns 1 row
    def row(self,command, *values):
        self.cur.execute(command, tuple(values))

        return self.cur.fetchone()

    # Returns a table
    def rows(self,command, *values):
        self.cur.execute(command, tuple(values))

        return self.cur.fetchall()

    # Returns a column
    def column(self,command, *values):
        self.cur.execute(command, tuple(values))

        return [item[0] for item in self.cur.fetchall()]

    # Executes a statement
    def execute(self,command, *values):
        self.cur.execute(command, tuple(values))

    # Executes a statement multiple times with different values
    def multiexec(self,command, valueset):
        self.cur.executemany(command, valueset)

    ########### PRE SCRAPPING FUNCS ###########

    # Aux func for agency_list
    def get_last_date(self):
        with open ("data/lastdate.txt","r") as fdate:
            ldate = fdate.read().strip()
        
        return ldate

    # Aux func for agency_list
    def update_last_date(self,new_date):
        with open("data/lastdate.txt","w") as fdate:
            fdate.write(new_date.strftime("%Y-%m-%d %H:%M:%S"))

    # Retrieves Agency List 
    def agency_list(self):

        query = """SELECT DISTINCT SourceUserCode,
                    (SELECT MAX(CreatedUTC) FROM replica.public.booking WHERE CreatedLocationCode = 'GDS') AS lastdate
                    FROM replica.public.booking
                    WHERE CreatedLocationCode = 'GDS'
                          AND CreatedUTC >= %s
                          AND LEN(SourceUserCode) >= 5
                          """
        
        query2 ="""SELECT DISTINCT SourceUserCode,
                    (SELECT MAX(CreatedUTC) FROM replica.public.booking WHERE CreatedLocationCode = 'GDS') AS lastdate
                    FROM replica.public.booking
                    WHERE CreatedLocationCode = 'GDS'
                          AND sourceusercode NOT IN (SELECT DISTINCT officeid FROM gds.am_agency)
                          AND LEN(SourceUserCode) >= 5
                          """

        lastdate = self.get_last_date()

        #results = self.rows(query,lastdate)
        results = self.rows(query2)
        #If there are no new agencies no need to update last_date
        if len(results) == 0:
            return [],lastdate
        new_last_date = results[0][1] # 2nd column is the same value for all records
        agencies = [x[0] for x in results] # 1st column corresponds to agencies

        return agencies,new_last_date
    
    def iata_list(self):
        query = """SELECT DISTINCT iata
                    FROM replica.gds.esmash_consolidado
                          """

        results = self.rows(query)
        if len(results) == 0:
            return []
        return [x[0] for x in results]

    # RTMarket directional -> ORIGIN_DEST != DEST_ORIGIN -> returns RT,Carrier
    def rtmarket_dir(self):

        query_deprecated = """WITH RutasCarriers AS 
                    (SELECT CONCAT(pjs.DepartureStation, pjs.ArrivalStation) AS RTMarket,
                            il.CarrierCode
                    FROM replica.public.passengerjourneysegment as pjs
                        LEFT JOIN replica.public.passengerjourneyleg as pjl
                                    ON pjs.PassengerID = pjl.PassengerID AND pjs.SegmentID = pjl.SegmentID
                        LEFT JOIN replica.public.inventoryleg as il ON pjl.InventoryLegID = il.InventoryLegID
                    WHERE pjs.CreatedUTC >= '2022-01-01'
                          AND il.CarrierCode IN ('JA', 'WJ', 'JZ'))
                SELECT DISTINCT *
                FROM RutasCarriers
                """
        
        query = """WITH current_date_cte AS (
                    SELECT CURRENT_DATE AS current_fecha
                    ),
                    fechas AS (
                        SELECT current_fecha AS f1,
                            current_fecha + INTERVAL '99 days' AS f2
                        FROM current_date_cte
                    ),
                    RutasCarriers AS (
                        SELECT CONCAT(DepartureStation, ArrivalStation) AS RTMarket,
                            CarrierCode
                    FROM replica.gds.dbt_jetsmart_leg_segs
                    WHERE departuredate >= (SELECT f1 from fechas) AND departuredate < (SELECT f2 from fechas)
                    )
                    SELECT DISTINCT *
                    FROM RutasCarriers
        """
        
        rutas = []
        carriers = []
        for ryc in self.rows(query,None):
            ruta,carrier = ryc
            rutas.append(ruta)
            carriers.append(carrier)
        if 'AEPMVD' not in rutas:
            rutas.append('AEPMVD')
            carriers.append('WJ')
        if 'MVDAEP'not in rutas:
            rutas.append('MVDAEP')
            carriers.append('WJ')
        return rutas,carriers

    # RTMarket adirectional -> ORIGIN_DEST = DEST_ORIGIN -> returns RT,Carrier
    def rtmarket_adir(self):

        query_deprecated = """WITH RutasCarriers AS 
                    (SELECT CASE
                        WHEN pjs.DepartureStation < pjs.ArrivalStation THEN CONCAT(pjs.DepartureStation, pjs.ArrivalStation)
                        ELSE CONCAT(pjs.ArrivalStation, pjs.DepartureStation) END AS RTMarket,
                        il.CarrierCode

                       FROM replica.public.passengerjourneysegment as pjs
                            LEFT JOIN replica.public.passengerjourneyleg as pjl
                                      ON pjs.PassengerID = pjl.PassengerID AND pjs.SegmentID = pjl.SegmentID
                            LEFT JOIN replica.public.inventoryleg as il ON pjl.InventoryLegID = il.InventoryLegID
                       WHERE pjs.CreatedUTC >= '2022-01-01'
                             AND il.CarrierCode IN ('JA', 'WJ', 'JZ'))
                    SELECT DISTINCT *
                    FROM RutasCarriers
                """

        query = """WITH rango_fechas AS (
                    SELECT CURRENT_DATE - 30 AS inicio,
                        CURRENT_DATE + 90 as fin
                ),
                origenes_destinos AS (
                    SELECT DISTINCT
                        CASE
                            WHEN pjs.DepartureStation < pjs.ArrivalStation THEN pjs.departurestation
                            ELSE pjs.arrivalstation END AS origen,
                        CASE
                            WHEN pjs.DepartureStation < pjs.ArrivalStation THEN pjs.arrivalstation
                            ELSE pjs.departurestation END AS destino,
                        il.carriercode

                    FROM replica.public.passengerjourneysegment as pjs
                        LEFT JOIN replica.public.passengerjourneyleg as pjl
                                ON pjs.PassengerID = pjl.PassengerID AND pjs.SegmentID = pjl.SegmentID
                        LEFT JOIN replica.public.inventoryleg as il ON pjl.InventoryLegID = il.InventoryLegID
                WHERE pjs.CreatedUTC >= (SELECT inicio FROM rango_fechas)
                        AND pjs.CreatedUTC <= (SELECT fin FROM rango_fechas)
                        AND il.CarrierCode IN ('JA', 'WJ', 'JZ','J6')
                ),
                origenes_estaciones AS (
                    SELECT
                        COALESCE(o_st.citycode,origen) as new_origen,
                        COALESCE(d_st.citycode,destino) as new_destino,
                        origen,
                        destino,
                        carriercode
                    FROM origenes_destinos AS oyd
                    LEFT JOIN replica.public.station AS o_st
                        ON oyd.origen = o_st.stationcode
                    LEFT JOIN replica.public.station AS d_st
                        ON oyd.destino = d_st.stationcode
                ),
                rutascarriers AS (
                    SELECT DISTINCT
                        CASE WHEN new_origen < new_destino THEN CONCAT(new_origen,new_destino)
                        ELSE CONCAT(new_destino,new_origen) END as rtmarket,
                        carriercode
                    FROM origenes_estaciones
                )
                SELECT *
                FROM rutascarriers

                """
        
        rutas = []
        carriers = []
        for ryc in self.rows(query,None):
            ruta,carrier = ryc
            rutas.append(ruta)
            carriers.append(carrier)
        return rutas,carriers

    #Aux Func for PNR List
    def get_pnr_last_date(self):
        with open ("data/pnr_lastdate.txt","r") as fdate:
            ldate = fdate.read().strip()
        
        return ldate
    
    def update_pnr_last_date(self,new_date):
        with open("data/pnr_lastdate.txt","w") as fdate:
            fdate.write(new_date)
    
    def pnrs_list(self):
        lastdate = self.get_pnr_last_date()
        '''
        query = """SELECT recordlocator, recordcode, 
                    (SELECT MAX(CreatedUTC) FROM REZ0QOD01.Rez.Booking WHERE CreatedLocationCode = 'GDS') AS lastdate
                    FROM REZ0QOD01.Rez.Booking b
                    LEFT JOIN REZ0QOD01.Rez.BookingRecordLocator brl ON b.BookingID = brl.BookingID
                    WHERE b.CreatedLocationCode = 'GDS'
                          AND b.CreatedUTC >= '2023-01-30' AND b.CreatedUTC < '2023-02-06' 
                          """
        '''
        query ="""SELECT DISTINCT recordlocator,recordcode, 
                (SELECT MAX(BookingDateLTCL) FROM REZ0QWB01.dev.dev_cuitcuil) as lastdate
                FROM REZ0QWB01.dev.dev_cuitcuil
                WHERE dom_int = 'INT'
                AND BookingDateLTCL >= ?;
        """

        server = self.ods_credentials['host']+','+self.ods_credentials['port']
        ods = pyodbc.connect('DRIVER={SQL Server};SERVER='+server+';DATABASE='+self.ods_credentials['instance']+';UID='+self.ods_credentials['user']+';PWD='+ self.ods_credentials['passw'])
        ods_cur = ods.cursor()
        #ods_cur.execute(query)
        ods_cur.execute(query,lastdate)
        results = ods_cur.fetchall()
        ods_cur.close()
        ods.close()
        #If there are no new pnrs no need to update last_date
        if len(results) == 0:
            return [],[],lastdate
        new_last_date = results[0][2] # 3rd column is the same value for all records
        pnrs = [x[0] for x in results] # 1st column corresponds to agencies
        recordcodes = [x[1] for x in results] 
        return pnrs,recordcodes,new_last_date

    ########### POST SCRAPPING FUNCS ###########

    def copy_redshift_to_ods(self):
        #Time varies
        server = self.ods_credentials['host']+','+self.ods_credentials['port']
        ods = pyodbc.connect('DRIVER={SQL Server};SERVER='+server+';DATABASE='+self.ods_credentials['instance']+';UID='+self.ods_credentials['user']+';PWD='+ self.ods_credentials['passw'])
        ods_cur = ods.cursor()
        rs_data =[(x) for x in self.rows("SELECT * FROM replica.gds.am_agency")]
    
        ods_cur.execute("TRUNCATE TABLE dbo.AM_AgencyMaster")
        ods_cur.executemany("INSERT INTO dbo.AM_AgencyMaster VALUES (?,?,?,?,?,?,?,?,?,?,?)",rs_data)
        ods_cur.commit()

        ods_cur.close()
        ods.close()
        return

    def upload_agencias(self):
        #Upload to gds.am_agency, utilities.am_agencymaster, ods -> dev.am_agency
        self.execute("begin;")

        #upload to gds.am_agency
        query1 = """CREATE TEMPORARY TABLE temp_am_agencies
            (LIKE gds.am_agency)"""
        self.execute(query1,None)
        query2 = f"""COPY temp_am_agencies from 's3://bi-data-jetsmart/amadeus/data_agencias.csv'
            CREDENTIALS'aws_access_key_id={self.credentials['aws_key']};aws_secret_access_key={self.credentials['aws_secret_key']}'
        CSV QUOTE AS '"' delimiter AS ',' IGNOREHEADER 1;"""
        self.execute(query2,None)
        query3 = """DELETE FROM gds.am_agency
            WHERE gds.am_agency.officeid IN (SELECT officeid FROM temp_am_agencies);"""
        self.execute(query3,None)
        query4 = """INSERT INTO gds.am_agency
            SELECT *
            FROM temp_am_agencies;"""
        self.execute(query4,None)

        #utilities.am_agencymaster is a copy of gds.am_agency

        query5 = """TRUNCATE TABLE utilities.am_agencymaster"""
        self.execute(query5,None)

        query6 = """INSERT INTO utilities.am_agencymaster SELECT * FROM gds.am_agency"""
        self.execute(query6,None)

        self.execute("commit;")

    def upload_iatas(self):
        self.execute("begin;")
        query1 = """CREATE TEMPORARY TABLE temp_am_iatas
            (LIKE gds.am_iata_scrap)"""
        self.execute(query1,None)
        query2 = f"""COPY temp_am_iatas from 's3://bi-data-jetsmart/amadeus/data_iatas.csv'
            CREDENTIALS'aws_access_key_id={self.credentials['aws_key']};aws_secret_access_key={self.credentials['aws_secret_key']}'
        CSV QUOTE AS '"' delimiter AS ',' IGNOREHEADER 1;"""
        self.execute(query2,None)
        query3 = """DELETE FROM gds.am_iata_scrap
            WHERE gds.am_iata_scrap.iata_used_in_scraping IN (SELECT iata_used_in_scraping FROM temp_am_iatas);"""
        self.execute(query3,None)
        query4 = """INSERT INTO gds.am_iata_scrap
            SELECT *
            FROM temp_am_iatas;"""
        self.execute(query4,None)
        self.execute("commit;")


    def upload_tarifas(self):
        self.execute("begin;")

        query0 = """TRUNCATE TABLE gds.am_tarifs"""
        self.execute(query0,None)

        query1 = """CREATE TEMPORARY TABLE temp_am_tarifs
            (LIKE gds.am_tarifs)"""
        self.execute(query1,None)

        query2 = f"""COPY temp_am_tarifs from 's3://bi-data-jetsmart/amadeus/data_tarifas.csv'
            CREDENTIALS'aws_access_key_id={self.credentials['aws_key']};aws_secret_access_key={self.credentials['aws_secret_key']}'
        CSV QUOTE AS '"' delimiter AS ',' IGNOREHEADER 1;"""

        self.execute(query2,None)
        query4 = """INSERT INTO gds.am_tarifs
            SELECT *
            FROM temp_am_tarifs;"""
        self.execute(query4,None)

        self.execute("commit;")


    def upload_timetable(self):
        self.execute("begin;")
        query1 = """CREATE TEMPORARY TABLE temp_am_timetable
            (LIKE gds.am_timetable)"""
        self.execute(query1,None)

        query2 = f"""COPY temp_am_timetable from 's3://bi-data-jetsmart/amadeus/data_timetable.csv'
            CREDENTIALS'aws_access_key_id={self.credentials['aws_key']};aws_secret_access_key={self.credentials['aws_secret_key']}'
        CSV QUOTE AS '"' delimiter AS ',' IGNOREHEADER 1;"""
        
        self.execute(query2,None)
        query4 = """INSERT INTO gds.am_timetable
            SELECT *
            FROM temp_am_timetable;"""
        self.execute(query4,None)

        self.execute("commit;")


    def upload_schedules(self):
        self.execute("begin;")
        query1 = """CREATE TEMPORARY TABLE temp_am_schedules
            (LIKE gds.am_schedules)"""
        self.execute(query1,None)

        query2 = f"""COPY temp_am_schedules from 's3://bi-data-jetsmart/amadeus/data_schedules.csv'
            CREDENTIALS'aws_access_key_id={self.credentials['aws_key']};aws_secret_access_key={self.credentials['aws_secret_key']}'
        CSV QUOTE AS '"' delimiter AS ',' IGNOREHEADER 1;"""
        
        self.execute(query2,None)
        query4 = """INSERT INTO gds.am_schedules
            SELECT *
            FROM temp_am_schedules;"""
        self.execute(query4,None)

        self.execute("commit;")
    
    def upload_cuitcuil(self):
        self.execute("begin;")
        query1 = """CREATE TEMPORARY TABLE temp_am_cuitcuil
            (LIKE gds.am_cuitcuil)"""
        self.execute(query1,None)

        query2 = f"""COPY temp_am_cuitcuil from 's3://bi-data-jetsmart/amadeus/data_cuitcuil.csv'
            CREDENTIALS'aws_access_key_id={self.credentials['aws_key']};aws_secret_access_key={self.credentials['aws_secret_key']}'
        CSV QUOTE AS '"' delimiter AS ',' IGNOREHEADER 1;"""

        self.execute(query2,None)
        query3 = """DELETE FROM gds.am_cuitcuil
            WHERE gds.am_cuitcuil.recordcode IN (SELECT recordcode FROM temp_am_cuitcuil);"""
        self.execute(query3,None)
        query4 = """INSERT INTO gds.am_cuitcuil
            SELECT *
            FROM temp_am_cuitcuil;"""
        self.execute(query4,None)
        self.execute("commit;")