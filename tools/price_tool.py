__all__ = ['is_within_price_distance']

def is_within_price_distance(current_price, target_price, threshold_percent = 0.7):
    """
    计算当前价格是否在目标价格的指定距离范围内。
    
    :param current_price: 当前价格
    :param target_price: 目标价格
    :param threshold_percent: 距离阈值（百分比，如 1 表示 1%）
    :return: bool 如果在范围内返回 True，否则返回 False
    """
    if target_price <= 0:
        return False
    
    # 计算实际距离百分比
    actual_distance = abs(current_price - target_price) / target_price * 100
    
    return actual_distance <= threshold_percent
