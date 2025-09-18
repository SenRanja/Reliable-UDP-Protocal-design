import re
import secrets
import socket
import os
import struct
import sys
import threading
import time


def clean_UDP_sessions(UDP_session_list):
    'Garbage collector: It is used to clear thoes packets with response but long ago. To avoid memory leakage'
    global session_garbage_time
    # UDP_session_list: UDP sessions [ {uid: , REQ: , RES: } ]
    current_timestamp = time.time()
    for Usl in UDP_session_list:
        res_time_stamp_pack = Usl['RES'][8:16]
        time_stamp = struct.unpack("!d", res_time_stamp_pack)[0]
        if current_timestamp - time_stamp >= session_garbage_time:
            UDP_session_list.remove(Usl)
            print(f"Remove Usl {Usl}")


def read_credentials() -> dict:
    'return user-pass dict: user_pass_dict[user] = passwd'
    user_pass_dict = {}
    with open('credentials.txt', 'r', encoding='utf-8') as f:
        lines = [line.strip() for line in f]
    for line in lines:
        user, passwd = line.split()
        user_pass_dict[user] = passwd
    return user_pass_dict


def login(msg: str, UDP_authentication_dict: list) -> bytes:
    # msg is the username
    username = msg
    user_pass_dict = read_credentials()

    # check if user logged
    logged_flag = False
    for au in UDP_authentication_dict:
        if au['username'] == username and au['log'] == True:
            logged_flag = True
            break

    # 1. it's a logged username, dont let he log
    if logged_flag == True:
        res_data = username.encode() + b" has already logged in"
        return res_data

    # generate cookie
    cookie = secrets.token_bytes(4)  # 4 bytes

    # 2. new user
    if username not in user_pass_dict:
        # new user
        res_data = cookie + b"New user, enter password: "
        UDP_authentication_dict.append(
            {
                'cookie': cookie,
                'username': username,
                'log': False,
                'new': True,
            }
        )
        return res_data
    else:
        # 3. user with right passwd
        # 4. user with wrong passwd
        res_data = cookie + b"Enter password: "
        UDP_authentication_dict.append(
            {
                'cookie': cookie,
                'username': username,
                'log': False,
                'new': False,
            }
        )
        return res_data


def password(msg, UDP_authentication_dict, cookie):
    user_pass_dict = read_credentials()
    welcome_text = "Welcome to the forum\n"
    commands_text = "Enter one of the following commands: CRT, MSG, DLT, EDT, LST, RDT, UPD, DWN, RMV, XIT: "
    print("Client authenticating")
    for uad in UDP_authentication_dict:
        if uad['cookie'] == cookie:
            # 2. new user
            if uad['new'] == True:
                uad['log'] = True

                # add the new passwd
                with open('credentials.txt', 'a', encoding='utf-8') as f:
                    f.write(
                        f"{uad['username']} {msg}\n"
                    )
                print(f'New user: {uad["username"]} successfully logged in')
                return commands_text.encode()
            else:
                username = uad['username']
                correct_password = user_pass_dict[username]
                # 3. user with right passwd
                if msg == correct_password:
                    print(f'{username} successfully login')
                    uad['log'] = True
                    return welcome_text.encode() + commands_text.encode()
                # 4. user with wrong passwd
                else:
                    print(f'incorrect: {username} {msg}')
                    return "Invalid password".encode()


def find_user(UDP_authentication_dict, cookie) -> dict:
    # ret user according to cookie
    for uad in UDP_authentication_dict:
        if uad['cookie'] == cookie:
            return uad


def CRT(text, user) -> bytes:
    '''user is
        {
            'cookie': cookie,
            'username': username,
            'log': False,
            'new': True,
        }'''
    global active_threads

    command, thread = text.split(' ', 1)
    if os.path.exists(thread):
        return f"Thread {thread} exists".encode()
    with open(thread, 'w') as f:
        f.write(user['username'] + '\n')

    print(f"{user['username']} issued CRT")
    print(f"Thread {thread} created")

    active_threads.append(thread)
    return f"Thread {thread} created".encode()


def MSG(text, user) -> bytes:
    global active_threads
    command, thread, msg = text.split(' ', 2)

    if (not os.path.isfile(thread)) or (thread not in active_threads):
        return b'No such thread'

    # get post order
    post_order = 0
    with open(thread, 'r') as f:
        content = f.readlines()
    content = [line.strip() for line in content]
    for c in content:
        res = re.match(r"^(\d+) (\w+): (.*)$", c)
        if res:
            max_order = int(res.group(1))
            if max_order > post_order:
                post_order = max_order
    post_order += 1

    with open(thread, 'a') as f:
        f.write(f"{post_order} {user['username']}: {msg}\n")

    print(f"{user['username']} issued MSG")
    print(f"Message posted to {thread} thread")

    return f"Message posted to {thread} thread".encode()


def DLT(text, user) -> bytes:
    '''user is
        {
            'cookie': cookie,
            'username': username,
            'log': False,
            'new': True,
        }'''
    command, thread, num2DLT = text.split(' ', 2)
    username = user['username']

    # target line
    target = {}  # Keys: order username msg

    # new file
    new_lines = []

    if not os.path.isfile(thread):
        return b'No such thread'

    with open(thread, 'r') as f:
        content = f.readlines()

    content = [line.strip() for line in content]
    flag_add_1 = False
    for c in content:
        res = re.match(r"^(\d+) (\w+): (.*)$", c)

        if res and flag_add_1 == False:
            # DLT msg
            if num2DLT == res.group(1):
                target['order'] = res.group(1)
                target['username'] = res.group(2)
                target['msg'] = res.group(3)
                flag_add_1 = True
            # Before self msg lines
            else:
                new_lines.append(c)
        # After msg lines
        elif res and flag_add_1 == True:
            head_num = res.group(1)
            head_num = int(head_num) - 1
            new_lines.append(f"{head_num} {res.group(2)}: {res.group(3)}")
        # file upload lines
        else:
            new_lines.append(c)

    if flag_add_1==False:
        return b'No such number in the thread'

    if target['username'] == username:
        with open(thread, 'w') as f:
            f.write('\n'.join(new_lines) + '\n')
        print(f"{user['username']} issued DLT")
        print(f"Thread {thread} deleted one message")
        return b'The message has been deleted'
    else:
        return b'The message belongs to another user and cannot be edited'


def EDT(text, user) -> bytes:
    global active_threads

    command, thread, num, msg = text.split(' ', 3)
    username = user['username']

    # target line
    target = {}  # Keys: order username msg

    # new file
    new_lines = []

    if not os.path.isfile(thread):
        return b'No such thread'

    edit_flag = False
    with open(thread, 'r') as f:
        content = f.readlines()
    content = [line.strip() for line in content]
    for c in content:
        res = re.match(r"^(\d+) (\w+): (.*)$", c)
        if res:
            if num == res.group(1):
                target['order'] = res.group(1)
                target['username'] = res.group(2)
                target['msg'] = res.group(3)

                new_lines.append(f"{target['order']} {target['username']}: {msg}")
                edit_flag = True
                continue

        new_lines.append(c)

    if edit_flag == False:
        return b'No such number in the thread'

    if target['username'] == username:
        with open(thread, 'w') as f:
            f.write('\n'.join(new_lines) + '\n')
        print(f"{user['username']} issued EDT")
        print(f"Thread {thread} edited one message")
        return b'The message has been edited'
    else:
        return b'The message belongs to another user and cannot be edited'

def LST() -> bytes:
    global active_threads

    # file_list = os.listdir()
    # to_remove = {'credentials.txt', 'client.py', 'server.py'}
    # lst = [x for x in file_list if x not in to_remove and os.path.isfile(x)]

    if active_threads == []:
        return "No threads to list".encode()
    else:
        data = "The list of active threads:\n"+ '\n'.join(active_threads).rstrip()
        return data.encode()

def RDT(text, user) -> bytes:
    command, thread = text.split()

    if not os.path.isfile(thread):
        return b'No such thread'

    with open(thread, 'r') as f:
        content = f.readlines()
    content.pop(0)

    print(f"{user['username']} issued RDT")
    print(f"Thread {thread} read")

    if content == []:
        return f"Thread {thread} is empty".encode()
    else:
        return ''.join(content).rstrip().encode()


def UPD(text, user) -> bytes:
    command, thread, filename = text.split(' ', 2)
    username = user['username']

    if not os.path.isfile(thread):
        return b'No such thread'

    UPD_filename = f"{thread} {filename}"
    if os.path.isfile(UPD_filename):
        return b'The file has been updated!'

    with open(thread, 'a') as f:
        f.write(f"{username} uploaded {filename}\n")

    print(f"{user['username']} issued UPD")
    print(f"{user['username']} uploaded {filename} to {thread} thread")

    return f"{filename} uploaded to {thread} thread".encode()

def DWN(text, user) -> bytes:
    command, thread, filename = text.split(' ', 2)

    if os.path.isfile(f"{thread}-{filename}"):

        print(f"{user['username']} issued DWN")
        print(f"{user['username']} downloaded {filename} from {thread} thread")

        return f"{filename} successfully downloaded".encode()
    else:
        return f"File does not exist in Thread {thread}".encode()

def RMV(text, user)->bytes:
    '''user is
        {
            'cookie': cookie,
            'username': username,
            'log': False,
            'new': True,
        }'''
    global active_threads

    command, thread = text.split(' ')
    username = user['username']

    # if not os.path.isfile(thread):
    if thread not in active_threads:
        return f"{thread} doesn't exist".encode()

    with open(thread, 'r') as f:
        content = f.readlines()

    contents = [line.strip() for line in content]

    target_username = contents[0]


    if target_username == username:

        to_delete_files = []

        for c in contents[1:]:
            res = re.match(r"^(\d+) (\w+): (.*)$", c)
            if res == None:
                # non-MSG, then files
                if 'uploaded' in c:
                    up, _, filename = c.split()
                    thread_filename = f"{thread}-{filename}"
                    to_delete_files.append(thread_filename)

        for tdf in to_delete_files:
            if os.path.isfile(tdf):
                os.remove(tdf)
        os.remove(thread)
        active_threads.remove(thread)

        print(f"{user['username']} issued RMV")
        print(f"Thread {thread} removed")

        return f'Thread {thread} removed '.encode()
    else:
        return b'The thread was created by another user and cannot be removed'

def XIT(text, user, UDP_authentication_dict)->bytes:
    '''user is
        {
            'cookie': cookie,
            'username': username,
            'log': False,
            'new': True,
        }'''
    # clear the user session
    UDP_authentication_dict.remove(user)
    print(f"{user['username']} exited")
    return "Goodbye".encode()

# Routes
def message_handle(req_data, UDP_authentication_dict) -> bytes:
    'routes'
    commands_text = "Enter one of the following commands: CRT, MSG, DLT, EDT, LST, RDT, UPD, DWN, RMV, XIT: "

    cookie = req_data[:4]
    text = req_data[4:].decode()

    flag_argument = True
    if ' ' in text:
        command, msg = text.split(' ', 1)
    else:
        flag_argument = False
        command = text
    # [routes]
    # authentication commands
    if command == 'login':
        # no need cookie
        data = login(msg, UDP_authentication_dict)
    elif command == 'pwd':
        data = password(msg, UDP_authentication_dict, cookie)
    elif command == 'CRT':
        user = find_user(UDP_authentication_dict, cookie)
        if not flag_argument:
            data_text = "Incorrect syntax for " + command + "\n" + commands_text
            data = data_text.encode()
        else:
            data = CRT(text, user)
            data = data + b'\n' + commands_text.encode()
    elif command == 'MSG':
        user = find_user(UDP_authentication_dict, cookie)
        if not flag_argument:
            data_text = "Incorrect syntax for " + command + "\n" + commands_text
            data = data_text.encode()
        else:
            check_spaces = text.split()
            if len(check_spaces) >= 3:
                data = MSG(text, user)
                data = data + b'\n' + commands_text.encode()
            else:
                data_text = "Incorrect syntax for " + command + "\n" + commands_text
                data = data_text.encode()
    elif command == 'DLT':
        user = find_user(UDP_authentication_dict, cookie)
        if not flag_argument:
            data_text = "Incorrect syntax for " + command + "\n" + commands_text
            data = data_text.encode()
        else:
            check_spaces = text.split()
            if len(check_spaces) == 3:
                data = DLT(text, user)
                data = data + b'\n' + commands_text.encode()
            else:
                data_text = "Incorrect syntax for " + command + "\n" + commands_text
                data = data_text.encode()
    elif command == 'EDT':
        user = find_user(UDP_authentication_dict, cookie)
        if not flag_argument:
            data_text = "Incorrect syntax for " + command + "\n" + commands_text
            data = data_text.encode()
        else:
            check_spaces = text.split()
            if len(check_spaces) >= 4:
                data = EDT(text, user)
                data = data + b'\n' + commands_text.encode()
            else:
                data_text = "Incorrect syntax for " + command + "\n" + commands_text
                data = data_text.encode()
    elif command == 'LST':
        # LST needs no args
        if flag_argument == False:
            data = LST()
            data = data + b'\n' + commands_text.encode()
        else:
            data_text = "Incorrect syntax for " + command + "\n" + commands_text
            data = data_text.encode()
    elif command == 'RDT':
        user = find_user(UDP_authentication_dict, cookie)
        if not flag_argument:
            data_text = "Incorrect syntax for " + command + "\n" + commands_text
            data = data_text.encode()
        else:
            check_spaces = text.split()
            if len(check_spaces) == 2:
                data = RDT(text, user)
                data = data + b'\n' + commands_text.encode()
            else:
                data_text = "Incorrect syntax for " + command + "\n" + commands_text
                data = data_text.encode()
    elif command == 'UPD':
        user = find_user(UDP_authentication_dict, cookie)
        if not flag_argument:
            data_text = "Incorrect syntax for " + command + "\n" + commands_text
            data = data_text.encode()
        else:
            check_spaces = text.split()
            if len(check_spaces) == 3:
                data = UPD(text, user)
                data = data + b'\n' + commands_text.encode()
            else:
                data_text = "Incorrect syntax for " + command + "\n" + commands_text
                data = data_text.encode()
    elif command == 'DWN':
        user = find_user(UDP_authentication_dict, cookie)
        if not flag_argument:
            data_text = "Incorrect syntax for " + command + "\n" + commands_text
            data = data_text.encode()
        else:
            check_spaces = text.split()
            if len(check_spaces) == 3:
                data = DWN(text, user)
                data = data + b'\n' + commands_text.encode()
            else:
                data_text = "Incorrect syntax for " + command + "\n" + commands_text
                data = data_text.encode()
    elif command == 'RMV':
        user = find_user(UDP_authentication_dict, cookie)
        if not flag_argument:
            data_text = "Incorrect syntax for " + command + "\n" + commands_text
            data = data_text.encode()
        else:
            check_spaces = text.split()
            if len(check_spaces) == 2:
                data = RMV(text, user)
                data = data + b'\n' + commands_text.encode()
            else:
                data_text = "Incorrect syntax for " + command + "\n" + commands_text
                data = data_text.encode()
    elif command == 'XIT':
        user = find_user(UDP_authentication_dict, cookie)
        if not flag_argument:
            data = XIT(text, user, UDP_authentication_dict)
        else:
            data_text = "Incorrect syntax for " + command + "\n" + commands_text
            data = data_text.encode()
    else:
        data = b"Invalid command\n" + commands_text.encode()
    return data


def tcp_server(IP, port):
    buffer_size = 1024
    serverSocket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    serverSocket.bind((IP, port))

    print('The TCP server starts')

    serverSocket.listen(5)
    while True:
        try:
            connectionSocket, addr = serverSocket.accept()
            first_initial_bytes = connectionSocket.recv(100)
            command, filename = first_initial_bytes.rstrip(b'\x00').decode().split()

            if command == 'UPD':
                with open(filename, 'wb') as f:
                    # client initially sends 100 bytes initial state
                    # finished file transmission
                    while (chunk := connectionSocket.recv(buffer_size)):
                        f.write(chunk)
                connectionSocket.close()
            elif command == 'DWN':
                # client initially sends 100 bytes initial state
                # finished file transmission
                with open(filename, 'rb') as f:
                    while (chunk := f.read(buffer_size)):
                        connectionSocket.sendall(chunk)
                connectionSocket.close()
        except Exception as e:
            print("Print tcp server exception:", e)

def udp_server(IP, port):
    # UDP sessions [ {uid: , REQ: , RES: } ]
    # every request triggers UDP sessions check, remove thoese beyond 20s according to RES TIMESTAMP
    UDP_session_list = []
    UDP_authentication_dict = []

    serverSocket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    serverSocket.bind((IP, port))

    print('The UDP server starts')

    while True:
        try:
            datagram, clientAddress = serverSocket.recvfrom(4096)

            # [Request]
            # uid in the first 8 bytes
            uid = datagram[0:8]

            # Timestamp in the second 8 bytes
            time_stamp_pack = datagram[8:16]  # double
            time_stamp = struct.unpack("!d", time_stamp_pack)[0]


            # [Respond]
            flag_duplication = False
            # check if in UDP_session_list
            ## duplication
            for usl in UDP_session_list:
                if usl['uid'] == uid and usl['REQ'] == datagram:
                    serverSocket.sendto(usl['RES'], clientAddress)
                    flag_duplication = True
                    break
            if flag_duplication == True:
                continue
            ## new response
            else:
                res_time_stamp = time.time()  # double, 8 bytes
                res_time_stamp_pack = struct.pack("!d", res_time_stamp)
                res_protocol_header = uid + res_time_stamp_pack

                # send data
                try:
                    res_data = message_handle(datagram[16:], UDP_authentication_dict)
                except Exception as me:
                    print("message_handle exception:", me)
                res_datagram = res_protocol_header + res_data
                serverSocket.sendto(res_datagram, clientAddress)

                # record the new REQ and RES
                UDP_session_list.append({
                    'uid': uid,
                    'REQ': datagram,
                    'RES': res_datagram,
                })

            clean_UDP_sessions(UDP_session_list)
        except Exception as e:
            print("Print udp server exception:", e)


def socket_listen(IP, port):
    print("Waiting for clients")
    # daemon=True means if main process exits, then the threads will exit also. Otherwise process must wait them to finish.
    threading.Thread(target=udp_server, args=(IP, port), daemon=False).start()
    threading.Thread(target=tcp_server, args=(IP, port), daemon=False).start()


def main():
    global IP
    global port

    IP = '127.0.0.1'
    if len(sys.argv) < 2:
        print("Usage: python server.py [server_port]")
        sys.exit(1)
    port = int(sys.argv[1])

    print(f"{IP}:{port}")

    # socket establishment
    socket_listen(IP, port)

# [Global variables]
IP = None
port = None
active_threads = []
session_garbage_time = 1.0 * 120 # seconds

if __name__ == '__main__':
    main()
