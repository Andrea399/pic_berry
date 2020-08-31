# Import smtplib for the actual sending function
import smtplib

from email.mime.text import MIMEText
MyMail = 'andrea399.pi@gmail.com'
MyMailPW = 'raspberry69'
#ToMail = 'andrea399.s@gmail.com'
ToMail = 'a.sant@serielsrl.it'

text = "Rischio distacco contatore\n POTENZA:"
text1 = str(3210)



def SendMail(subject,text,text1):
    message = '%s\n\n%s' % (text, text1)
    m = MIMEText(message)

    m['Subject'] = subject
    m['From'] = MyMail
    m['To'] = ToMail
    print(m)
    mail = smtplib.SMTP('smtp.gmail.com',587)
    mail.ehlo()
    mail.starttls()
    mail.login(MyMail,MyMailPW)
    mail.sendmail(MyMail,ToMail, m.as_string())
    mail.close()


oggetto = "ALERT da PiC & Berry"
SendMail(oggetto, text, text1)
