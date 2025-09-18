import os
import socket
import struct
import sys
import time
import secrets


class UdpClient:
    def __init__(self, ip, port):
        self.sock_target = (ip, port)
        self.clientSocket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.clientSocket.settimeout(0.1)  # seconds
        self.retries = 1200
        self.cookie = b'\x00\x00\x00\x00'

    def get_cookie(self, cookie: bytes):
        self.cookie = cookie

    def send(self, data: bytes):
        if type(data) == str:
            data = data.encode()

        # First 8 bytes
        uid = secrets.token_bytes(8)

        # Second 8 bytes
        time_stamp = time.time()  # double, 8 bytes
        time_stamp_pack = struct.pack("!d", time_stamp)

        # print(f"uid: {uid}, time_stamp: {time_stamp}")

        protocal_header = uid + time_stamp_pack

        datagram = protocal_header + self.cookie + data

        self.clientSocket.sendto(datagram, self.sock_target)

        for i in range(self.retries):
            try:
                res_datagram = self.recv()
                res_uid = res_datagram[0:8]
                if res_uid == uid:
                    return res_datagram[16:]
            except socket.timeout:
                self.clientSocket.sendto(datagram, self.sock_target)
                continue

    def recv(self):
        # receive
        received_gram, serverAddress = self.clientSocket.recvfrom(4096)
        return received_gram

    def close(self):
        self.clientSocket.close()


if __name__ == '__main__':
    IP = '127.0.0.1'
    # Handle the listening port
    if len(sys.argv) < 2:
        print("Usage: python client.py [server_port]")
        sys.exit(1)
    port = int(sys.argv[1])

    BUFFER_SIZE = 1024

    # [Authentication]
    while True:
        udp_client = UdpClient(IP, port)

        username = input("Enter username: ")
        if username=="" or username is None or ' ' in username:
            print("Username cannot be empty")
            continue

        log_data = "login " + username
        res = udp_client.send(log_data.encode())

        # 1. it's a logged username, dont let he log
        if b"already logged in" in res:
            print(res.decode())
            udp_client.close()
            continue
        else:
            # 2. new user
            # 3. user with right passwd
            # 4. user with wrong passwd
            cookie = res[:4]
            # print(f"cookie: {cookie}")
            udp_client.get_cookie(cookie)
            text = res[4:].decode()
            # print(f"text: {text}")

            pwd = input(text)
            if pwd == "" or pwd is None or ' ' in pwd:
                print("password cannot be empty")
                continue

            pwd_data = "pwd " + pwd
            res = udp_client.send(pwd_data.encode())
            # print(f"RES: {res}")
            res_text = res.decode()
            print(res_text)
            if "Enter one of the following commands" in res_text:
                # log in successfully
                break
            else:
                # log failed
                udp_client.close()
                continue

    # [Interaction]
    while True:
        try:
            # starts from "Enter one of the following commands: ... ... "
            user_input = input()

            # UPD needs to judge if the file exists
            if user_input.startswith("UPD") and len(user_input.split())==3:
                command, thread, filename = user_input.split(' ', 2)
                if not os.path.isfile(filename):
                    print(f"{filename} doesn't exist!")
                    res = udp_client.send('No such file'.encode())
                    res_text = res.decode()
                    print(res_text)
                    continue


            res = udp_client.send(user_input.encode())
            res_text = res.decode()
            print(res_text)


            # UPD & DWN
            # >>>>>>>>>>>>>>>>>>>>>
            # According to server's response, cliend indeed to upload the file
            if user_input.startswith("UPD") and " uploaded to " in res_text:
                command, thread, filename = user_input.split(' ', 2)

                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.connect((IP, port))
                # firstly client should send specific length bytes to state
                initial_byttes = f'UPD {thread}-{filename}'.encode().ljust(100, b'\x00')
                s.sendall(initial_byttes)
                # file transmission
                with open(filename, 'rb') as f:
                    while (chunk := f.read(BUFFER_SIZE)):
                        s.sendall(chunk)
                s.close()
            elif user_input.startswith("DWN") and "successfully downloaded" in res_text:
                command, thread, filename = user_input.split(' ', 2)
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.connect((IP, port))
                initial_byttes = f'DWN {thread}-{filename}'.encode().ljust(100, b'\x00')
                s.sendall(initial_byttes)
                with open(filename, 'wb') as f:
                    while (chunk := s.recv(BUFFER_SIZE)):
                        f.write(chunk)
                s.close()
            # >>>>>>>>>>>>>>>>>>>>>

            # Exit
            elif user_input == "XIT" and "Goodbye" in res_text:
                break
        except Exception as ex:
            print(ex)

