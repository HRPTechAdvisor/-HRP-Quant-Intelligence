import os,time,httpx
def main():
    token=os.environ['QUANT_ACCESS_TOKEN']
    symbols=os.environ.get('QUANT_SYMBOLS','SPY').split(',')
    while True:
        for s in symbols:
            try:
                r=httpx.post(os.getenv('QUANT_URL','http://127.0.0.1:8000')+'/api/paper/rebalance',headers={'X-Access-Token':token},json={'ticker':s.strip(),'max_dollars':100},timeout=60)
                print(s,r.status_code,flush=True)
            except httpx.HTTPError as e: print(type(e).__name__,flush=True)
        time.sleep(3600)
if __name__=='__main__': main()
