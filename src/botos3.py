import boto3 

#End user MUST have .aws folder with config and credential files

class Botos3:

    def __init__(self):
        self.s3 = boto3.resource('s3')
        self.bucket_name = 'bi-data-jetsmart'
    
    def upload_file(self,local_file,s3_filename):

        s3_path = f'amadeus/{s3_filename}'
        data = open(local_file,'rb')
        self.s3.Bucket(self.bucket_name).put_object(Key=s3_path,Body=data)