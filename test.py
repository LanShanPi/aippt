import json

# 读取JSON文件
with open('/data/hzl_domain/aippt/rays_ppt/result_domain/6687d484-e1c1-4aab-a552-cd55feedee16/images.json', 'r', encoding='utf-8') as f:
    data = json.load(f)  # 解析为Python字典/列表

keys = list(data.keys())  # 获取所有键
print(keys)
image_url = data[keys[0]]["image_url"]
print(image_url)