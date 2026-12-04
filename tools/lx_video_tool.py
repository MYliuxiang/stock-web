import os

def get_video_files(folder_path):
    """
    获取指定文件夹及其子文件夹中的所有视频文件
    参数:
        folder_path (str): 需要搜索的文件夹路径
    返回:
        list: 包含所有视频文件的绝对路径的列表
    """
    supported_video_extensions = (".mp4", ".avi", ".mkv", ".mov", ".flv")
    video_files = []

    # 遍历文件夹及其子文件夹
    for root, dirs, files in os.walk(folder_path):
        for file in files:
            # 检查文件扩展名是否在支持的列表中
            if file.lower().endswith(supported_video_extensions):
                file_path = os.path.join(root, file)
                video_files.append(file_path)

    return video_files