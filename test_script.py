import time
import colorama
import paramiko
from paramiko import SSHException
from colorama import Fore, init
import subprocess

# init(autoreset=True)
#
# try:
#     result = subprocess.run(
#         'adb shell',
#         shell=True,
#         text=True,
#         capture_output=True
#     )
#
#     if result.returncode == 0:
#         print( result.stdout.strip())
#     else:
#         print(f"Error: {result.stderr.strip()}")
# except Exception as e:
#          print(f"Exception occurred: {str(e)}")
#
# def con_ssh(host, user, secret):
#     # port = 2220
#     s = False
#     client = paramiko.SSHClient()
#     client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
#     try:
#         client.connect(hostname=host,
#                        username=user,
#                        password=secret)
#         print(Fore.LIGHTGREEN_EX + "->  host:", str(host), Fore.LIGHTGREEN_EX + "login:", str(user),
#               Fore.LIGHTGREEN_EX + "password:",
#               str(secret))
#         channel_1 = client.invoke_shell()
#         channel_1.send('cd  /oem/yolov8_inference/2/results/\n')
#         channel_1.send('cat result.txt\n')
#         time.sleep(2)
#         output = channel_1.recv(5000)
#         print(output.decode())
#         s = True
#     except (Exception, SSHException):
#         print(Fore.RED + "->  host:", str(host), Fore.RED + "login:", str(user),
#               Fore.RED + "password:",
#               str(secret))
#     finally:
#         if s:
#             client.close()
#             print(colorama.Fore.YELLOW + "-> Session has closed!!!")
#
#
# con_ssh(host='172.32.0.93', user='root', secret='luckfox')

import subprocess


def open_adb_shell():
    try:
        # Запускаем adb shell в интерактивном режиме
        process = subprocess.Popen(
            ["adb", "shell"],  # Команда для выполнения
            stdin=subprocess.PIPE,  # Для ввода команд
            stdout=subprocess.PIPE,  # Для получения вывода
            stderr=subprocess.PIPE,  # Для получения ошибок
            text=True  # Работа с текстом вместо байтов
        )
        process.stdin.write("adb pull /oem/yolov8_inference/2/results/result.txt C:/Luckfox/result.txt\n")
        process.stdin.flush()
        output = process.stdout.readline()
        if output:
            print(output.strip())

    # Завершаем процесс
        process.terminate()

    except Exception as e:
         print(f"Ошибка: {e}")

# Пример вызова
if __name__ == "__main__":
    open_adb_shell()
