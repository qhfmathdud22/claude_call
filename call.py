import sys
import os

sys.stdout.reconfigure(encoding="utf-8")

if len(sys.argv) < 2:
    print("사용법: python call.py \"전달할 메시지\"")
    sys.exit(1)

message = " ".join(sys.argv[1:])
script_dir = os.path.dirname(os.path.abspath(__file__))
message_file = os.path.join(script_dir, "pending_message.txt")

with open(message_file, "w", encoding="utf-8") as f:
    f.write(message)

print(f"전송 완료")
