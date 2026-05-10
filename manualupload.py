from src.botos3  import Botos3
from src.redshift import RS_Database

s3 = Botos3()
rs = RS_Database()

#s3.upload_file('data/data_timetable.csv','data_timetable.csv')
#rs.upload_timetable()

s3.upload_file('data/data_schedules.csv','data_schedules.csv')
rs.upload_schedules()
rs.close()

# s3.upload_file('data/data_tarifas.csv','data_tarifas.csv')
# rs.upload_tarifas()
# rs.close()

#s3.upload_file('data/data_agencias.csv','data_agencias.csv')
#rs.upload_agencias()
#print("Copying to ODS")
#rs.copy_redshift_to_ods()
#rs.close()