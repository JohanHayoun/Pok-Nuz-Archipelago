"""AP 0.6.8 generic Lua response contract, receipt path only.
A malformed acknowledgement is ambiguous, not a successful write/refusal.
"""
async def strict_request(bizhawk, ctx, guards, operations, *, write):
    import base64, binascii
    req = [dict(type='GUARD', address=a, expected_data=base64.b64encode(bytes(v)).decode('ascii'), domain=d) for a,v,d in guards]
    if write:
        req += [dict(type='WRITE',address=a,value=base64.b64encode(bytes(v)).decode('ascii'),domain=d) for a,v,d in operations]
    else:
        req += [dict(type='READ',address=a,size=n,domain=d) for a,n,d in operations]
    stream=ctx.streams
    try:
        res=await bizhawk.send_requests(ctx,req)
        if type(res) is not list or len(res)!=len(req):raise ValueError('response count')
        data=[];failed=None
        for q,r in zip(req,res):
            if type(r) is not dict:raise ValueError('response object')
            if failed is not None:
                if r!=failed or type(r.get('value')) is not bool or type(r.get('address')) is not int:raise ValueError('failed guard suffix')
                continue
            if q['type']=='GUARD':
                if set(r)!={'type','value','address'} or r['type']!='GUARD_RESPONSE' or type(r['value']) is not bool or type(r['address']) is not int or r['address']!=q['address']:raise ValueError('guard response')
                if not r['value']:failed=r
            elif q['type']=='WRITE':
                if r!={'type':'WRITE_RESPONSE'}:raise ValueError('write response')
            else:
                if set(r)!={'type','value'} or r['type']!='READ_RESPONSE' or type(r['value']) is not str:raise ValueError('read response')
                b=base64.b64decode(r['value'],validate=True)
                if len(b)!=q['size'] or base64.b64encode(b).decode('ascii')!=r['value']:raise ValueError('read value')
                data.append(b)
        if failed is not None:
            if write:
                import logging
                logging.getLogger("Client").warning("Nuz diagnostic: write guard refused at 0x%08x",failed["address"])
            return False if write else None
        return True if write else data
    except Exception as e:
        # Also quarantine parser/connector errors; an ERROR can follow earlier writes.
        if ctx.streams is stream:bizhawk.disconnect(ctx)
        if isinstance(e,bizhawk.RequestFailedError):raise
        raise bizhawk.RequestFailedError('Nuz receipt: ambiguous connector response') from e
