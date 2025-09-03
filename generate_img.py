import base64
from openai import OpenAI
import requests
import json
from loguru import logger


client = OpenAI(        
    api_key="sk-pKsrM4BKCTXveDYO5kCgrHYUxCNURbMKBzChqJ5ybxitK4rA", # 将这里换成你在便携AI聚合API后台生成的令牌
    base_url="https://api.bianxie.ai/v1")

def upload_image(image_path):
    # 定义URL
    url = "http://weixin.5rs.me/raysserve/v1.0/readArticle/obsUpload"
    # 定义文件和字符串参数
    files = {
        'file': ('demo.jpg', open(image_path, 'rb'), 'image/jpg')  # 假设文件类型为image/jpeg
    }
    data = {}

    # 发送POST请求
    response = requests.post(url, files=files, data=data)
    response.raise_for_status()  # 检查请求是否成功
    # 输出响应内容
    result = json.loads(response.text)
    files['file'][1].close()
    return result["data"]["url"]

def get_img_discription(text):
    prompt = f"""
        你是一位专业的 PPT 配图设计大师，擅长为展示内容匹配具有艺术感与象征意义的抽象风格图片。每当你看到【PPT 展示内容】时，你都能构思出一幅充满想象力与表现力的图像。

        你需要根据【PPT 展示内容】生成一段描述性文字，这段文字将作为图像生成模型的提示词，用以创作一幅抽象艺术风格的画面。你描述的内容应注重情绪、色彩、构图与象征性意象的表达，风格接近梵高《星夜》一类的抽象油画风。

        风格要求：
        1. 抽象艺术风（abstract art style），类似于梵高星空画、印象派或表现主义风格。
        2. 强调色彩情绪与构图表现，而非具象再现。

        输出要求：
        1. 描述必须传达出画面情绪、意象、配色与艺术风格。
        2. 用词简洁而富有表现力，避免叙述性语言或过度具体的具象描述。
        3. 严格只输出图像提示词内容，不包含其他解释或文字。

        【PPT 展示内容】：
        {text}
        """
    response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": prompt},
            ]
        )
    result = response.choices[0].message.content
    return result
    

def generate_image(texts,task_name):
    results = {}
    for i,text in enumerate(texts):
        image_discription = get_img_discription(text)
        results[f"image_{i}"] = {}
        img = client.images.generate(
            model="gpt-image-1",
            prompt=f"""{image_discription}""",
        )
        image_bytes = base64.b64decode(img.data[0].b64_json)
        with open(f"./result_domain/{task_name}/output.jpg", "wb") as f:
            f.write(image_bytes)
        image_url = upload_image(f"./result_domain/{task_name}/output.jpg")
        results[f"image_{i}"]["image_url"] = image_url
        results[f"image_{i}"]["image_text"] = text
        results[f"image_{i}"]["image_discription"] = image_discription
        logger.info(f"任务{task_name}，第{i}张图片生成完毕，图片描述：{image_discription}，图片源文本：{text}")
    with open(f"./result_domain/{task_name}/images.json", "w", encoding="utf-8") as f:
        f.write(json.dumps(results, ensure_ascii=False, indent=4))
    logger.info(f"图片生成完毕，保存到 ./result_domain/{task_name}/images.json")
    return results

# print(generate_image(["Hello! I'm #teacher_name#, your English teacher. I’m really happy to see you in my class. Are you happy?"]))

# print(get_img_discription("Hello! I'm #teacher_name#, your English teacher. I’m really happy to see you in my class. Are you happy?"))