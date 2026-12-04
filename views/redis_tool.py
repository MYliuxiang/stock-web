from manger import redis_store

redis_zhibokey = 'kpkey'
redis_zhibokey1 = 'kpkey1'

# redis_candidate_codes = 'candidate_codes'
# redis_selected_codes = 'selected_codes'
# redis_last_dates = 'last_dates'
# redis_top5_concept = 'top5_concept'
# redis_kpl_token = 'kpl_token'
# redis_tld_token = 'tld_token'
# redis_login_count = 'login_count'
# redis_lx_last_trade_date = 'lx_last_trade_date'
# redis_lx_kpl_hot_concepts = 'kpl_hot_concepts'
# redis_lx_golpe_stocks = 'golpe_stocks'
# redis_lx_callAuction_stocks = 'callAuction_stocks'
# redis_lx_gop_stocks = 'gop_stocks'

def get_zhibokey():
    return redis_store.get(redis_zhibokey)
def set_zhibokey(zhibokey):
    redis_store.set(redis_zhibokey, zhibokey)

def get_zhibokey1():
    return redis_store.get(redis_zhibokey1)
def set_zhibokey1(zhibokey):
    redis_store.set(redis_zhibokey1, zhibokey)






