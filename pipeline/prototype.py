import urllib.request, zipfile, io, json, re, hashlib, datetime, bz2, lzma, zlib, struct
import xml.etree.ElementTree as ET
from collections import defaultdict

class RangeFile(io.RawIOBase):
    def __init__(self,url):
        self.url=url; self.pos=0
        req=urllib.request.Request(url,method='HEAD')
        with urllib.request.urlopen(req,timeout=30) as r:
            self.size=int(r.headers['Content-Length'])
    def seekable(self): return True
    def tell(self): return self.pos
    def seek(self,off,whence=0):
        self.pos=off if whence==0 else self.size+off if whence==2 else self.pos+off
        return self.pos
    def read(self,n=-1):
        if n<0: n=self.size-self.pos
        if n<=0: return b''
        req=urllib.request.Request(self.url,headers={'Range':f'bytes={self.pos}-{self.pos+n-1}'})
        with urllib.request.urlopen(req,timeout=60) as r: data=r.read()
        self.pos+=len(data); return data
    def readable(self): return True

rows=json.load(open('index_sample_pf.json'))[:12]
by_batch=defaultdict(list)
for r in rows: by_batch[r['XML_BATCH_ID']].append(r)
filings=[]; grants=[]; quarantine=[]
NS={'e':'http://www.irs.gov/efile'}
def txt(el,path):
    x=el.find(path,NS); return x.text.strip() if x is not None and x.text else None
def money(s):
    try: return int(round(float(s)*100)) if s not in (None,'') else None
    except: return None
for batch,brows in by_batch.items():
    url=f'https://apps.irs.gov/pub/epostcard/990/xml/2025/{batch}.zip'
    print('batch',batch,url)
    z=zipfile.ZipFile(RangeFile(url))
    names=set(z.namelist())
    for r in brows:
        oid=r['OBJECT_ID']
        cand=[n for n in names if oid in n]
        if not cand:
            quarantine.append({'object_id':oid,'rule':'xml_not_in_batch','batch':batch}); continue
        try:
            raw=z.read(cand[0])
        except NotImplementedError:
            info=z.getinfo(cand[0]); rf=z.fp; rf.seek(info.header_offset)
            hdr=rf.read(30); sig,ver,flag,method,mt,md,crc,csize,usize,nlen,elen=struct.unpack('<IHHHHHIIIHH',hdr)
            rf.read(nlen+elen); comp=rf.read(info.compress_size)
            import inflate64
            raw={9:inflate64.Inflater().inflate,12:bz2.decompress,14:lzma.decompress}.get(method,lambda b:zlib.decompress(b,-15))(comp)
            print('manual decompress method',method,cand[0],len(raw))
        root=ET.fromstring(raw)
        ein=txt(root,'.//e:Filer/e:EIN') or r['EIN']
        name=txt(root,'.//e:Filer/e:BusinessName/e:BusinessNameLine1Txt') or r['TAXPAYER_NAME']
        period_end=txt(root,'.//e:TaxPeriodEndDt')
        amended=txt(root,'.//e:AmendedReturnInd')
        # 990PF grants: SupplementaryInformationGrp? Grants paid lines under IRS990PF: GrantOrContributionPdDurYrGrp
        glines=root.findall('.//e:GrantOrContributionPdDurYrGrp',NS)
        f_grants=[]
        for g in glines:
            recip=txt(g,'e:RecipientBusinessName/e:BusinessNameLine1Txt') or txt(g,'e:RecipientPersonNm')
            amt=money(txt(g,'e:Amt'))
            purpose=txt(g,'e:GrantOrContributionPurposeTxt')
            city=txt(g,'e:RecipientUSAddress/e:CityNm'); state=txt(g,'e:RecipientUSAddress/e:StateAbbreviationCd')
            if amt is None or amt<0:
                quarantine.append({'object_id':oid,'rule':'grant_amount_invalid','recipient':recip}); continue
            rec={'funder_ein':ein,'funder_name':name,'recipient_name_raw':recip,'recipient_ein':None,
                 'recipient_city':city,'recipient_state':state,'amount_cents':amt,'purpose_text':purpose,
                 'tax_period_end':period_end,'filing_id':oid,'recipient_match_status':'unmatched',
                 'source':'irs_990_xml','source_batch':batch}
            f_grants.append(rec)
        total=sum(g['amount_cents'] for g in f_grants)
        filings.append({'filing_id':oid,'ein':ein,'name':name,'form_type':'990PF','tax_period_end':period_end,
                        'amended':amended in ('true','1','X'),'grant_lines':len(f_grants),
                        'grants_paid_cents_lines':total,'qualifies_as_funder':total>0,
                        'xml_sha256':hashlib.sha256(raw).hexdigest()[:16],'source_batch':batch})
        grants+=f_grants
        print(name,ein,period_end,'grants',len(f_grants),'total $',total/100)
out={'generated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source':'IRS TEOS 2025 index + batch XML (range-extracted)',
     'filings':filings,'grants':grants,'quarantine':quarantine}
json.dump(out,open('prototype_output.json','w'),indent=1)
print('SUMMARY filings',len(filings),'grants',len(grants),'quarantine',len(quarantine),
      'funders',sum(f['qualifies_as_funder'] for f in filings),
      'total $',sum(g['amount_cents'] for g in grants)/100)
