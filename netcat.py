#!/usr/bin/env python3
import argparse
import socket
import shlex
import sys
import subprocess
import threading
import textwrap

def execute(cmd):
    """
    Executes a command on local system and returns output
    """

    cmd = cmd.strip()
    if not cmd:
        return

    try:
        #check_output runs command and returns the output
        #stderr=subprocess.STDOUT merges error into output
        output = subprocess.check_output(shlex.split(cmd), stderr=subprocess.STDOUT)
        return output.decode()
    except subprocess.CalledProcessorError as e:
        #if command fails, return error message
        return e.output.decode()
    except Exception as e:
        return f"Failed to execute command: {e}"

class NetCat:
    def __init__(self, args, buffer = None):
        self.args = args
        self.buffer = buffer

        #create socket object
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

        #SO_REUSEADDR allows to restart server immediately without waiting
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    def run(self):
        """
        Entry point: decided if we are listener or sender(server or client)
        """
        if self.args.listen:
            self.listen()
        else:
            self.send()

    def send(self):
        """
        client mode: connects to a target and send/recieves data
        """
        #connect to target
        self.socket.connect((self.args.target, self.args.port))

        #if we have buffer, send first
        if self.buffer:
            self.socket.send(self.buffer)

        #start interactive loop
        try:
            while True:
                #receive data from server
                recv_len = 1
                response = ""
                #recieve data when there no more data
                while recv_len:
                    data = self.socket.recv(4096)
                    recv_len = len(data)
                    response += data.decode()

                    if recv_len < 4096:
                        break

                if response:
                    print(response, end="")

                #wait for user input
                buffer = input()
                buffer += "\n"

                #send to server
                self.socket.send(buffer.encode())

        except KeyboardInterrupt:
            print("[*] User terminated.")
            self.socket.close()
            sys.exit()

    def listen(self):
        """
        Server mode: Listens for connections
        """
        self.socket.bind((self.args.target, self.args.port))
        self.socket.listen(5)
        print(f"[*] Listening on {self.args.target}:{self.args.port}")

        while True:
            client_socket, _ = self.socket.accept()
            
            #spin up new thread to handle new client
            client_thread = threading.Thread(
                target=self.handle, args =(client_socket,)
            )
            client_thread.start()
        
    def handle(self, client_socket):
        """
        Handles logic for file uploads, command execution or shell
        """
        #1 Execute specific command
        if self.args.execute:
            output = execute(self.args.execute)
            client_socket.send(output.encode())

        #2 Upload a file
        elif self.args.upload:
            file_buffer = b''
            while True:
                data = client_socket.recv(4096)
                if data:
                    file_buffer += data
                else:
                    break
            with open(self.args.upload, 'wb') as f:
                f.write(file_buffer)

            message = f'Saved file {self.args.upload}'
            client_socket.send(message.encode())

        #3 Command Shell
        elif self.args.command:
            cmd_buffer = b''
            while True:
                try:
                    #show a prompt to client
                    client_socket.send(b'BHP: #> ')

                    #recieve command until we see newline
                    while b'\n' not in cmd_buffer:
                        cmd_buffer += client_socket.recv(64)

                    #execute command
                    response = execute(cmd_buffer.decode())
                    if response:
                        client_socket.send(response.encode())

                    #clear buffer
                    cmd_buffer = b''
                except Exception as e:
                    print(f"[*] Server killed: {e}")
                    self.socket.close()
                    sys.exit()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description="BHP Net Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent('''Example:
            netcat.py -t 192.168.1.108 -p 5555 -l -c #command shell
            netcat.py -t 192.168.1.108 -p 5555 -l -u=mytest.txt #upload to file
            netcat.py -t 192.168.1.108 -p 5555 -l -e=\"cat /etc/passwd\" #execute command
            echo 'ABC' | ./netcat.py -t 192.168.1.108 -p 135 #echo text to server port 135
            netcat.py -t 192.168.1.108 -p 5555 #connect to server
        '''))

    parser.add_argument('-c', '--command', action='store_true', help='command shell')
    parser.add_argument('-e', '--execute', help='execute specified command')
    parser.add_argument('-l', '--listen', action='store_true', help='listen')
    parser.add_argument('-p', '--port', type=int, default=5555, help='specified port')
    parser.add_argument('-t', '--target', default='192.168.1.203', help='specified IP')
    parser.add_argument('-u', '--upload', help='upload file')

    args = parser.parse_args()

    #if we arent listening,we assume we send data from stdin
    # #this prevents script from hanging if no data is piped
    if args.listen:
        buffer = b''
    else:
        #check if data is being piped to stdin
        if not sys.stdin.isatty():
            buffer = sys.stdin.read().encode()
        else:
          buffer = b''

    nc = NetCat(args, buffer)
    nc.run()
                          
        
        




