from tools import http_client

# 发送消息通知
def send_push_message(content,title = "开盘啦",sound = "bell"):
    try:
        title = title
        contentstr = content + "\n"
        sound = sound
        push = http_client.get(f'https://api.day.app/dRRkdzQtg23PepRjH23tkn/{title}/{contentstr}?sound={sound}')
    except Exception as e:
        print(e)
# 发送消息通知
def send_push_copy_message(content,copy = "",title = "开盘啦",sound = "alarm", url = "http://106.55.226.103/hot"):
    try:
        title = title
        contentstr = content + "\n"
        sound = sound
        push = http_client.get(f'https://api.day.app/dRRkdzQtg23PepRjH23tkn/{title}/{contentstr}?sound={sound}&copy={copy}&url={url}')
    except Exception as e:
        print(e)