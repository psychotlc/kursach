import requests
from datetime import datetime, timedelta
import os.path
import time
import time
import colorama
import paramiko
from paramiko import SSHException
from colorama import Fore, init


def connection_ssh(user, host, secret, url):
    file_received = False
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(hostname=host,
                       username=user,
                       password=secret)
        print(Fore.LIGHTGREEN_EX + "->  host:", str(host), Fore.LIGHTGREEN_EX + "login:", str(user),
              Fore.LIGHTGREEN_EX + "password:",
              str(secret))
        channel_1 = client.invoke_shell()
        channel_1.send('cd  /oem/yolov8_inference/2/results/\n')
        time.sleep(2)
        output = channel_1.recv(5000)
        print(output.decode())
        channel_1.send('ls\n')
        time.sleep(2)
        output = channel_1.recv(5000)
        print(output.decode())
        while not os.path.exists(r'/oem/yolov8_inference/2/results/result.txt'):
            print("PSPSPSPSPSPSPSPSPPS")
            time.sleep(1)
        file_received = True
        channel_1.send('cat result.txt\n')
        time.sleep(2)
        output = channel_1.recv(5000)
        print(output.decode())
        with open(file='result.txt', mode='r') as f:
            line = f.readline().split()[0]
        check_in_datetime = datetime.strptime(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "%Y-%m-%d %H:%M:%S")
        context = {
            'full_name': line,
            'date': check_in_datetime.date(),
            'check_in': check_in_datetime.time()
        }
        response = requests.post(url, data=context)
        if response.status_code == 200:
            try:
                print("Ответ:", response.json())
            except ValueError:
                print("Ошибка: ответ не является JSON:", response.text)
        else:
            print(f"Ошибка: статус ответа {response.status_code}")
            print("Тело ответа:", response.text)
        if file_received:
            channel_1.send('rm -rf result.txt\n')
            time.sleep(2)
            output = channel_1.recv(5000)
            print(output.decode())
            channel_1.send('ls\n')
            time.sleep(2)
            output = channel_1.recv(5000)
            print(output.decode())

    except (Exception, SSHException):
        print(Fore.RED + "->  host:", str(host), Fore.RED + "login:", str(user),
              Fore.RED + "password:",
              str(secret))

    # if file_received:
    #     client.close()
    #     print(colorama.Fore.YELLOW + "-> Session has closed!!!")


connection_ssh(host='172.32.0.93',
               user='root',
               secret='luckfox',
               url='http://127.0.0.1:8000/updateattendance/')

# url = 'http://127.0.0.1:8000/updateattendance/'
#
# while not os.path.exists(
#         r'C:\Users\Yaroslav Dolgov\Documents\STUDY\7 семестр\Курсовая работа\site\tracksys\result.txt'):
#     time.sleep(1)
#
# with open(file='result.txt', mode='r') as f:
#     line = f.readline().split()[0]
#     print(line)
#
# check_in_datetime = datetime.strptime(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "%Y-%m-%d %H:%M:%S")
#
# context = {
#     'full_name': line,
#     'date': check_in_datetime.date(),
#     'check_in': check_in_datetime.time()
# }
#
# response = requests.post(url, data=context)
#
# if response.status_code == 200:
#     try:
#         print("Ответ:", response.json())
#     except ValueError:
#         print("Ошибка: ответ не является JSON:", response.text)
# else:
#     print(f"Ошибка: статус ответа {response.status_code}")
#     print("Тело ответа:", response.text)
