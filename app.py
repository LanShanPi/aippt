from prompt import script_prompt,html_prompt,html_prompt_v3
from openai import OpenAI
import uuid
import os
from loguru import logger
import json
from generate_img import generate_image
import requests
import time



client = OpenAI(        
    api_key="sk-pKsrM4BKCTXveDYO5kCgrHYUxCNURbMKBzChqJ5ybxitK4rA", # 将这里换成你在便携AI聚合API后台生成的令牌
    base_url="https://api.bianxie.ai/v1")
url = 'https://api.bianxie.ai/v1/chat/completions'

def read_template(html_style):
    style = {
        "极简清新": "jijianqingxin",
        "简约大气": "jianyuedaqi",
        "文化艺术": "wenhuayishu",
        "明快活泼": "mingkuaihuopo",
        "卡通可爱": "katongkeai",
        "手绘童趣": "shouhuitongqu",
        "国风雅韵": "guofengyayun",
        "复古雅致": "fuguyazhi",
    }

    style_key = style.get(html_style, "jijianqingxin")
    # 获取css文件
    logger.info(f"获取<{style_key}>样式css文件")
    css_all_files = os.listdir("./style_css_template")
    matched_files = [f for f in css_all_files if style_key in f]
    style_css_file_path = f"./style_css_template/{matched_files[0]}" if matched_files else None
    style_css_file_url = upload_file(style_css_file_path, "css")
    # 获取html文件内容
    logger.info(f"获取<{style_key}>样式html文件")
    html_all_files = os.listdir("./html_template")
    matched_html_files = [f for f in html_all_files if style_key in f]
    style_html_file_path = f"./html_template/{matched_html_files[0]}" if matched_html_files else None
    with open(style_html_file_path, "r", encoding="utf-8") as f:
        html_content = f.read()
    return html_content,style_css_file_url

def upload_file(file_path,suffix):
    # 定义URL
    url = "http://weixin.5rs.me/raysserve/v1.0/readArticle/obsUpload"

    # 定义文件和字符串参数
    files = {
        'file': (f'4.{suffix}', open(file_path, 'rb'), f'web/{suffix}')  # 假设文件类型为web/html
    }
    data = {
    }

    # 发送POST请求
    response = requests.post(url, files=files, data=data)
    response.raise_for_status()  # 检查请求是否成功
    # 输出响应内容
    result = json.loads(response.text)
    # 关闭文件对象
    files['file'][1].close()
    return result["data"]["url"]

def gennerate_script(prompt,pattern,task_name,css_file_url=None,ppt_index=None):
    # claude-sonnet-4-20250514
    # gemini-2.5-pro-preview-06-05
    if "html" in pattern:
        logger.info(f"用claude生成html脚本")
        # 用claude生成html脚本
        response = client.chat.completions.create(
            model="claude-3-7-sonnet-20250219",
            messages=[
                {"role": "user", "content": prompt},
            ]
        )
        result = response.choices[0].message.content
        result = result.replace("css_file_url", css_file_url)
        with open(f"./result_domain/{task_name}/ppt_html_{ppt_index}.html", "w", encoding="utf-8") as f:
            f.write(result)
        img_oss_url = upload_file(f"./result_domain/{task_name}/ppt_html_{ppt_index}.html","html")
        return img_oss_url
    elif "script" in pattern:
        # 用Gemini生成讲解脚本
        logger.info(f"用Gemini生成讲解脚本")
        response = client.chat.completions.create(
            model="gemini-2.5-pro-preview-06-05",
            messages=[
                {"role": "user", "content": prompt},
            ]
        )
        result = response.choices[0].message.content
        result_list = result.split("&&&")
        # 去除每个脚本的首尾空格和换行符
        for i in range(len(result_list)):
            result_list[i] = result_list[i].strip()
        with open(f"./result_domain/{task_name}/script.json", "w", encoding="utf-8") as f:
            f.write(json.dumps(result_list, ensure_ascii=False, indent=4))
        return result_list


def generate_html(text,script_style,html_style, task_id=None):
    start = time.time()
    """
    Generate HTML content with the provided text, script style, and HTML style.
    
    Args:
        text (str): The text to be included in the HTML.
        script_style (str): The style for the script tag.
        html_style (str): The style for the HTML tag.
        task_id (str, optional): The ID for this task. Defaults to None.
        
    Returns:
        str: The generated HTML content.
    """
    
    task_name = task_id if task_id else str(uuid.uuid4())
    if not os.path.exists(f"./result_domain/{task_name}"):
        os.makedirs(f"./result_domain/{task_name}")
    logger.info(f"收到新任务，生成任务目录: {task_name}")
    logger.info(f"任务：{task_name} 基本信息：讲解类型：<{script_style}>，ppt风格：<{html_style}>，源文本：{text}")

    logger.info(f"任务：{task_name} 开始生成讲解脚本")
    script = script_prompt.format(book_content=text, script_style=script_style)
    script_content_list= gennerate_script(prompt=script, pattern="script", task_name=task_name)
    logger.info(f"任务：{task_name} 生成讲解脚本完成，脚本为：{script_content_list}")

    logger.info(f"任务：{task_name} 开始生成配图")
    image_url = generate_image(script_content_list, task_name)
    logger.info(f"任务：{task_name} 生成配图完成")

    logger.info(f"任务：{task_name} 开始读取style、html模版")
    # 读取style、html模版
    html_content,style_css_file_url = read_template(html_style)
    # 将css公网链接先放入
    result = {}
    result["css_url"] = style_css_file_url
    # 生成每一页的html
    logger.info(f"任务：{task_name} 开始生成html")
    img_inf_list = list(image_url.keys())
    for i in range(len(script_content_list)):
        script_text = script_content_list[i]
        img_url = image_url[img_inf_list[i]]["image_url"]
        html = html_prompt_v3.format(html_template=html_content, ppt_content=script_text, ppt_image=img_url)
        html_url = gennerate_script(html, "html", task_name, ppt_index=i,css_file_url=style_css_file_url)
        result[f"slides_{i}"] = {
            "script_text": script_text,
            "html_url": html_url
        }
    result["task_name"] = task_name
    result["ppt_style"] = html_style
    result["ppt_script_style"] = script_style
    result["process_time"] = time.time() - start
    logger.info(f"当前任务执行完成，任务ID: {task_name}")
    return result



if __name__ == "__main__":
    text = """本章讲述了何家丽回城后在蔬菜公司工作及家庭生活的情况。家丽被分配到仓管组，工作勤恳，同时将工资全数上交家中补贴家用，受到家人尊重与依赖。然而，她因带回单位废弃的蔬菜而被举报“偷菜”，虽是误会但反映出单位同事间的嫉妒与复杂关系。
    与此同时，何家与大老汤家的矛盾再度升级。大老汤以“污蔑革命烈士”为由针对常胜，甚至非法拘禁审问。家丽发现后试图营救父亲，与大老汤发生冲突，最终两人从二楼坠下受伤。事件引发更大矛盾，虽经外贸局介入调查，但由于证词不一，大老汤反被认定为“见义勇为”。
    此外，家丽的大方与担当也体现在对妹妹们的关怀上，如用工资购买稀缺物品满足妹妹需求。然而，家庭内部仍面临诸多压力，包括秋芳等人下乡未归、经济负担沉重等问题。最后，汤为民的短暂出现为两家恩怨埋下新的伏笔。整体情节展现了特殊年代中普通家庭的生活困境与人际纠葛。"""
    script_style = "讲故事"
    html_style = "极简清新"
    generate_html(text, script_style, html_style)