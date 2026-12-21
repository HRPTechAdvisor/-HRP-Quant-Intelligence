import os,re,sqlite3,datetime
import httpx
from fastapi import FastAPI,HTTPException,Header
from fastapi.responses import FileResponse
from pydantic import BaseModel
from engine import analyze

app=FastAPI(title='HRP Quant Intelligence')
DB=os.getenv('QUANT_DB','quant.sqlite3')
def auth(token):
    secret=os.getenv('QUANT_ACCESS_TOKEN')
    if not secret or token!=secret: raise HTTPException(401,'Configure and provide access token')
def symbol(s):
    s=s.upper()
    if not re.fullmatch(r'[A-Z][A-Z0-9.]{0,9}',s): raise HTTPException(400,'Invalid symbol')
    return s
def headers():
    k=os.getenv('ALPACA_KEY'); v=os.getenv('ALPACA_SECRET')
    if not k or not v: raise HTTPException(503,'Alpaca paper credentials required')
    return {'APCA-API-KEY-ID':k,'APCA-API-SECRET-KEY':v}
def request(method,url,**kwargs):
    try:
        r=httpx.request(method,url,headers=headers(),timeout=20,**kwargs)
        r.raise_for_status(); return r.json()
    except httpx.HTTPError: raise HTTPException(502,'Broker/data request failed')
def bars(s):
    end=datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(days=1)
    start=end-datetime.timedelta(days=730)
    data=request('GET','https://data.alpaca.markets/v2/stocks/'+s+'/bars',params={'timeframe':'1Day','start':start.isoformat(),'end':end.isoformat(),'limit':1000,'adjustment':'all','feed':'iex'})
    return data.get('bars') or []
@app.get('/')
def home(): return FileResponse('dashboard.html')
@app.get('/api/analyze/{ticker}')
def research(ticker:str,x_access_token:str=Header(default='')):
    auth(x_access_token)
    try: return analyze(bars(symbol(ticker)))
    except ValueError as e: raise HTTPException(422,str(e))
class Trade(BaseModel):
    ticker:str
    max_dollars:float=100
@app.post('/api/paper/rebalance')
def rebalance(body:Trade,x_access_token:str=Header(default='')):
    auth(x_access_token)
    s=symbol(body.ticker)
    if not 1<=body.max_dollars<=100: raise HTTPException(400,'Paper order cap is $100')
    try: result=analyze(bars(s))
    except ValueError as e: raise HTTPException(422,str(e))
    base='https://paper-api.alpaca.markets/v2'
    account=request('GET',base+'/account')
    if account.get('trading_blocked'): raise HTTPException(409,'Account blocked')
    positions=request('GET',base+'/positions')
    orders=request('GET',base+'/orders',params={'status':'open'})
    if any(o['symbol']==s for o in orders): return {'status':'open order exists'}
    position=next((p for p in positions if p['symbol']==s),None)
    if result['signal']=='LONG' and not position:
        if float(account['cash'])<body.max_dollars: raise HTTPException(409,'Insufficient paper cash')
        order={'symbol':s,'notional':str(body.max_dollars),'side':'buy','type':'market','time_in_force':'day'}
    elif result['signal']=='CASH' and position and float(position['qty'])>0:
        order={'symbol':s,'qty':position['qty'],'side':'sell','type':'market','time_in_force':'day'}
    else: return {'status':'no change','analysis':result}
    day=datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    order['client_order_id']='hrp-'+s+'-'+day
    with sqlite3.connect(DB) as db:
        db.execute('CREATE TABLE IF NOT EXISTS attempts (id TEXT PRIMARY KEY)')
        try: db.execute('INSERT INTO attempts VALUES (?)',(order['client_order_id'],))
        except sqlite3.IntegrityError: return {'status':'already attempted today'}
    return {'paper_order':request('POST',base+'/orders',json=order),'analysis':result}
