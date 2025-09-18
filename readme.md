
# Reliable UDP Protocal design

Assignment: refer to `assignment_V1.0.pdf` and `assignment.pdf`.

Report: refer to `report.pdf`. This readme is extracted from the report.

## Disclaimer

This is my outcome of one specified course in my uni. It's just used to show my **foundamental network protocal design ability**.

Any **plagiarism** and **misconduct** is irrevelent with me, I will proactively provide any evidence to Uni if you copied my codes.

If you are lecturer or staff of the courses, and if you found anything improper for this repo, please contact me immediately by any ways: z5541664.

## Purpose

At the beginning of the reliability function of UDP, I just thought RDT 2.0 may be easy to implement, then I took a detour for this. 

Then I realized that what I should do is to establish a **Pseudo HTTP** based on **UDP**, because the assignment is similar to WEB server. There are only **one Request from the client** and **one Response from Server**, which is enough and the most concise.

![](img/2025-09-18-10-21-36.png)

# Mechanism

## UDP part

1. **Client** would send **UDP every 100ms (namely 0.1s)**, **until receive the response from the server**. The **max retry number is 1200. (changeable in the client code)**

2. **Server** would **maintain a table in memory** to record recent requests and corresponding responses. Every request will trigger server’s **Garbage Collection** (Remove records of the table which is **120s ago) (changeable in the client code)**, to **avoid memory leakage**.

![](img/2025-09-18-10-21-54.png)

## TCP part

### Upload

Firstly **client** would **actively** establish the TCP connection with the server, then send a bytes “**UPD {thread}-{filename}\x00\x00\x00 …**” with **length 100 bytes** and **padding of ‘\x00’**

Secondly the server reads **the first 100 bytes** from the TCP connection, then it knows to receive the stream into a file.

Finally client finds finishing the file transmission, so **client firstly send FIN to start tearing down**.

![](img/2025-09-18-10-22-09.png)

### Download

Firstly **client** would **actively** establish the TCP connection with the server, then send a bytes “**DWN {thread}-{filename}\x00\x00\x00 …**” with **length 100 bytes** and **padding of ‘\x00’**

Secondly the server reads **the first 100 bytes** from the TCP connection, then it knows to read the file into the TCP stream to the client.

Finally the server finds finishing the file transmission, so **the server firstly send FIN to start tearing down**.


## Packet Loss conditions

1.	**Request loss**: If client **does not meet response**, just **resend the same UDP datagram again**.

2.	Response loss: This case means **server did the execution of the request, but the response got lost**. Once **server receives a request**, then server will **check if the request is in the table**:

    (1)	It’s an **old** request and existing in the table: Server **just resend the response**.

    (2)	It’s a **new** request: Server **handle the new request** and **send the response**, and simultaneously the table records the new request and response items.

3.	**Duplication on Server**: Inherently the same condition with “It’s an old request and existing in the table”.

4.	**Duplication on Client**: No such cases. If client receives the response, then it will excute the next iteration with user, and ignore the duplicated response from the server.


## Protocal

### UDP part

Based on UDP protocal, to accomplish reability, I added **fixed first 20 bytes** as my protocal header.

| title | Bytes | description |
|-----|-----|-----|
| uid   | 8 [1:8]   | Because UDP connection is stateless, uid (**Unique identifier**) is used to mark the request and response are one pair.   |
| Timestamp   | 8 [9:16]   | Used to solve transmission out of order problem, but it’s useless in Salil lossy test (without out of order). However I remained it.  |
| cookie   | 4 [17:20] | About the authentication, default is 4 bytes of *\x00*. It has a corresponding **session on server** recorded by server, to express states: 1.	Inputted username without correct password 2.	Inputted username with correct password |



# Communication software

## Usage Environment

1.	**Python 3.8 and above**: Because I used Walrus operator in python, which requires high python interpreter versions, and CSE has python 3.11.2 meeting the requirement. 

2.	**Initial three files: credentials.txt (tutors need to put it when test), client.py and server.py.**


## Test descriptions

1.	I found the cases in the pdf had some nusances among the clients printing. Because the pdf mentioned that I don’t need to copy every output, and the cases in pdf don’t cover all the input conditions, **so I freely coded the output both client and server**.

2.	My program did a lot of expections handling as I can realize, and it can finish basicly all input cases, and the server probably won’t get down.

3.	The server **supports multiple users, please feel free to test all configurations**.

4.	It can afford **at least** *3331 lossy_proxy 56231 56232 -f 0.7 -r 0.7*



## TEST

Here is the test outputs on Tmux.
**Commands**:

    3331 lossy_proxy 56231 56232 -f 0.7 -r 0.7
    python3 server.py 56232
    python3 client.py 56231


