from datetime import datetime,timedelta,date
import pendulum
class Calendario:

    

    def __init__(self):
        pass

    def capitalize_between_number(self,fecha):
        numbers = '0123456789'
        out = ""
        mayus = False
        for l in fecha:
            if not mayus and l not in numbers:
                out +=l
                mayus = True
            else:
                out += l.lower()
        
        ndate = pendulum.from_format(out,"DMMMYY")
        return ndate.date()

    def today_datetime(self):
        return datetime.utcnow()

    def today(self):
        return datetime.utcnow().date()

    def this_week_monday(self):
        now = self.today()
        monday = now - timedelta(days = now.weekday())
        return monday

    def next_week_monday(self,current_monday):
        return current_monday+timedelta(days=7)
    
    def tomorrow(self,current_day):
      return current_day+timedelta(days=1)

    def last_week_monday(self,current_monday):
        return current_monday-timedelta(days=7)

    def format_date(self,date,format="%d%b"):
        return date.strftime(format)

    def next_n_months_mondays(self,n_weeks=24):
        current_monday = self.this_week_monday()
        mondays = [current_monday]
        for i in range(n_weeks):
            current_monday = self.next_week_monday(current_monday)
            mondays.append(current_monday)
        return mondays 
    
    def next_n_months_daily(self,n_weeks=24):
        #version de siempre 
        
        '''
        current_day = self.today()
        days = [current_day]
        for i in range(n_weeks*7):
            current_day = self.tomorrow(current_day)
            days.append(current_day)
        print(days[0])
        print(days[-1])
        return days 
        '''

        
        #version para fecha predeterminada
        start = date(2026, 4, 30) #YYYY, M, D
        end = date(2026, 6, 30) # Y , M , D
        days = []
        current_day = start
        while current_day <= end:
            days.append(current_day)
            current_day += timedelta(days=1)
        
        print(days[0])
        print(days[-1])
        return days 
        