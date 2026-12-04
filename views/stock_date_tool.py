import akshare as ak
from collections import Counter

def get_stock_date():
    res = ak.tool_trade_date_hist_sina()
    print(res)

def get_hot(hots):
    pass

def count_elements(arr):
    count_dict = {}
    for element in arr:
        if element in count_dict:
            count_dict[element] += 1
        else:
            count_dict[element] = 1
    return count_dict


if __name__ == '__main__':
    origin_hots = [["机器人概念","年报增长","通信","平台经济","算力","人工智能","汽车零部件","智能电网"],
            ["机器人概念","端侧AI","年报增长","芯片","股权转让","汽车零部件","零售","食品饮料"],
            ["机器人概念","通信","年报增长","ST板块","算力","保险","燃气轮机","智能电网"],
            ["机器人概念","保险","算力","银行","芯片","地产链","并购重组","智能驾驶"],
            ["人工智能","算力","机器人概念","年报增长","汽车零部件","通信","数字经济","芯片"],
            ["人工智能","金融概念","地产链","银行","年报增长","创投","并购重组","股权转让"],
            ["人工智能","算力","机器人概念","芯片","数字经济","金融概念","华为概念","北交所"],
            ["机器人概念","人工智能","汽车零部件","智能驾驶","算力","端侧AI","北交所","芯片"]]
    hots = [item for sublist in origin_hots for item in sublist]

    hot_sets = list(set(hots))
    count_dict = count_elements(hots)

    counter = Counter(hots)
    sorted_counts = counter.most_common()

    print(sorted_counts)

