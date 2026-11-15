#!/usr/bin/env python
# coding: utf-8

# # Utils for marc record sets 

# In[1]:


from io import StringIO
import pymarc
from pymarc import Record, marcxml, Field, Subfield, Indicators,   XMLWriter
import random
#local modules
import os
import sys
repopath=os.path.abspath('../Gitrepos/tkpy')
if repopath not in sys.path:
    sys.path.append(repopath)
    
import marcpy2

# debugging
import pdb
import traceback


# In[1]:


def unionRecords(*recordSets, form=0):
    #returns a dict (if form=0) or list of all unique records in recordSets (unique according to MMSId (fld 001))
    #Assumes that each recordset contains only unique records
    total=dict()
    for recs in recordSets:
        indx=marcpy2.indexRecords(recs)
        #Add records that are not in total already
        for mms in set(indx.keys()).difference(set(total.keys())):
            total[mms]=indx[mms]
    if form==0:
        return total
    else:
        return list(total.values())

def intersectionIDs (records1, records2):
    #Calculates intersection between data sets records1 and records2
    #Returns a list shared MMS Ids (value of field 001) 
    ids1= list(map (lambda x: x.get_fields('001')[0].value(), records1))
    ids2= list(map (lambda x: x.get_fields('001')[0].value(), records2))
    return list (set(ids1).intersection(ids2))

def mergeRecordIndexes(indexes):
    #indexes is a list of dicts, Each dict has a single object (record) as value
    #returns a Dict which is a merge between the dictionaries in indexes 
    #for keys that are found in more than one index, it is assumed that their values records are equal,
    #so just choose the last of them as values
    #Typically used to merge dicts created by marcpy2.indexRecords. Does the same as unionRecords with form=0
    #collect all keys
    allkeys=[]
    for ind in indexes:
        allkeys=list(set(allkeys).union(set(list(ind))))
    #Create the dictionary
    merged=dict()
    #Initialize
    #Collect values from dictionaries
    for k in sorted(allkeys):
        for ind in indexes:
            if k in ind.keys():    #list(d) == list(d.keys())
                merged[k]=ind[k]
    return merged

def fetchRecordsFromIndex(ids, recindex):
    #Returns a list of records corresponding to the ids (mms ids)
    #recindex is a dict as created by recordIndex
    res=[]
    for ide in ids:
        if ide in recindex.keys():
            res.append(recindex[ide])
    if len(ids) > len(res):
        print('Number of records not found:', len(ids)-len(res))
    return res

def termsWdollar2(records, fieldtag, sourcecode):
    #Identifies all fields in records with tag=fieldtag and $2=sourcecode
    #Returns a list of all unique terms (subfield a values) occurring in those fields
    terms=[]
    flds=marcpy2.filterFields(records, sourcecode, [fieldtag], subfieldtags=['2'])
    for fld in flds:
        val=fld.get_subfields('a')
        if val!= []:
            terms.append(val[0])
    return (list(set(terms)), len(terms))

def duplicateFields (f1, f2, compare=['a', '2'], comparetag=True):
    #Generalisering av duplicate655
    #OBS: Sjekker ikke indikatorer (felt med samme innhold (samme tag, samme delfelt) bør ikke forekomme)
    #If compareTag=True: Returns True iff f1 and f2 have equal tag and have exactly the same values on subfields listed in compare
    #If comaperTag=False:Returns True iff f1 and f2 have xactly the same values on subfields listed in compare
    #       irrespective of field tag
    #Note: Returns True even if both f1 and f2 are empty (no a, 2 nor 0 subfields) (if tags are the same of comparetag=False)
    #Note2: Compares only the subfields listed in compare. If f1 or f2 har mor subfields they are still seen as duplicates, as long as
    #       the subfields in compare have the same values in both f1 and f2
    lik=False if (comparetag and f1.tag!=f2.tag) else True
    i=0
    while lik and i < len(compare):
        s1=sorted(list(map (lambda x: x.strip(), f1.get_subfields(compare[i]))))
        s2=sorted(list(map (lambda x: x.strip(), f2.get_subfields(compare[i]))))
        if s1==s2:
            i+=1 
        else:
            lik=False
    return lik

def duplicateFieldsStrict (f1, f2):
    #Strict version of duplicateFiields
    # Returns Truue iff f1.tag ==f2.tag and f1.subfields_as_dict() == f2.subfields_as_dict()  
    #   That is, f1 and f2 hae exactly the same subfields with the same values
    # Note: Indicators are ignored
    #Convert the subfields dicts to having set values in stead of lists (in case of multiople occ of same subfield tag, 
    #        in different orders in the 2 fields) 
    sfLst1=f1.subfields_as_dict()
    sfLst2=f2.subfields_as_dict()
    sfSet1=dict()
    sfSet2=dict()
    for k in sfLst1:
        sfSet1[k]=set(sfLst1[k])
    for k in sfLst2:
        sfSet2[k]=set(sfLst2[k])
    return f1.tag == f2.tag and sfSet1 == sfSet2

def fieldInRecord(record,field, compare=['a', '2']):
    #Generalisation of genreInRecord
    #Returns True iff record contains a field with same tag as field
    #and which is a duplicate (according to duplicateFields with comparetag=True)
    #of field (field is assumed to be a 655 field)
    found=False
    flds=record.get_fields(field.tag)
    i=0
    while not found and i<len(flds):
        if duplicateFields(field, flds[i], compare, comparetag=True):
            found=True
        else:
            i+=1
    return found

def getFieldInRecord(record,field, compare=['a', '2']):
    #Like fieldInRecord (a Boolean func), but  actually returns either a Field object or None
    #    iff record contains a field with same tag as field
    #        and which is a duplicate (according to duplicateFields with comparetag=True)
    #        this record field is returned
    #    otherwise returns None
    recField=None
    flds=record.get_fields(field.tag)
    i=0
    while recField is None and i<len(flds):
        if duplicateFields(field, flds[i], compare, comparetag=True):
            recField=flds[i]
        else:
            i+=1
    return recField

def duplicatefieldsInRecord(record,ftag,compare=['a', '2']):
    # Somewhat similar to fieldInRecord, but instead of comparing an external field to 
    # the ones in record, this function looks for duplicates (according to duplicateFields) 
    # in the list record.get_fields(ftag)
    # Returns a list of duplicates (Field entities with tag=ftag)
    dupl=[]
    flist=record.get_fields(ftag)
    while len(flist)>1:
        focusfld=flist[0]
        for f in flist[1:]:
            if duplicateFields(focusfld, f, compare, comparetag=False)== True:
                dupl.append(f)
        flist=flist[1:]
    return list(set(dupl))

def multipleSubFields (records, fieldtag, subfieldtag):
    #Returns a list of records in records that have more than 1 occurrence og subfieldtag in any fieldtag
    res=[]
    for rec in records:
        flds=rec.get_fields(fieldtag)
        for fld in flds:
            if len(fld.get_subfields(subfieldtag)) >1:
                res.append(rec)
    return (list(set(res)))

def isbnNorm(record, sep='-'):
    #Returns a normalised version of the *first* isbn (020)
    isbn=''
    isbns=[]
    for f in record.get_fields('020'):
        isbns.extend(f.get_subfields('a'))
    if isbns!=[]:
        isbn=''.join(isbns[0].split(sep))
    return isbn

def nzMmsId(record):
    #Returns the nz MMsId of record, i.e. either MMSd (fld 001, or the last 035 with prefix (EXLNZ-47BIBSYS_NETWORK)
    ide=record.get_fields('001')[0].value()
    if ide.endswith('2201'):
        return ide
    else:
         for fld in record.get_fields('035'):
             if fld.get_subfields('a') !=[]:
                f35=fld.get_subfields('a')[0]
                if '(EXLNZ-47BIBSYS_NETWORK)' in f35:
                    ide=f35.partition(')')[2]    #strip off the EXLNZ... prefix
    if ide.endswith('2201'):
        return ide
    else:
        #001 does not end with 2201, and no 035 field with prefix (EXLNZ-47BIBSYS_NETWORK) was found
        return None

def mmsId(record):
    return record.get_fields('001')[0].value()

def overlap(bibl1, codebibl2):
    #Returns the overlap between the dataset bibl1 and another dataset indicated by 913$a<codebibl2>
    #That is, the records in bibl1 for which 913$a<codebibl2> exist
    #Tolerate 1st character lower and uppercase
    r='('+codebibl2[0].lower() + '|' + codebibl2[0].upper() + ')' + codebibl2[1:] #Parentheses are necessary!
    if bibl1 !=[]:
        result=marcpy2.filterRecords(bibl1, r,['913'])
    else:
        result= []
    return result

def replaceControlField(record, fild, newVal):
    # feld must be a field of type positional (00X) in record.
    # For replacing Leader, use replaceLeader
    #Removes fild from record
    #Adds a new field with same tag as fild but new value newVal
    newFld=Field(tag=fild.tag, data=newVal)
    record.remove_field(fild)
    record.add_ordered_field(newFld)
    
def replaceLeader(record, newLdrVal):
    #Assigns new value to the leader
    record.leader=newLdrVal

def addField(rec, ftag, subspec, inds=(' ', ' ')):
    #Creates a new Field as specified by ftag, subspec and inds
    # if rec does not contain an identical field, the new field is added to record, and returned
    # if rec does contain an identical field, this is returned and no new field is added.
    #Subspec is a dict with subfieldtags as keys, subfields values as values
    delfelt=[]
    for tg in subspec.keys():
        delfelt.append(Subfield(code=tg, value=subspec[tg]))
    felt= Field(
        tag = ftag,
        indicators = Indicators(inds[0], inds[1]),
        subfields = delfelt)
    #check if identical field in the record
    feltdupl=getFieldInRecord(rec, felt, compare=list(subspec.keys()))
    if feltdupl is None:
        rec.add_ordered_field(felt)
        return felt
    else:
        return feltdupl

def mergeFields (targetf, sourcef, sortfunc=None):
    #Merges the information in the Field objects targetf and sourcef
    #For subfields (tags) existing in both: Assign stag.value in sourcef to stag.value in targetf
    #For subfields in sourcef that are not in targetf, insert those in targetf
    #Does not touch subfields in targetf that are not in sourcef
    #return targetf, sortert i henhold til Marc21 sin ordnede liste over delfelter i hhv x00, x10 og x11
    sourcedict=sourcef.subfields_as_dict()
    for tg in sourcedict.keys():           #dict of (code : list of values)
        #Detele all tg subfields from targetf
        delTrg=targetf.delete_subfield(tg)   
        while delTrg is not None:
            delTrg=targetf.delete_subfield(tg)
        #Add (all) the tg subfield(s) from sourcef
        for subf in sourcedict[tg]:
            targetf.add_subfield(tg, subf)
    targetf.subfields.sort(key=sortfunc)
    return targetf


# In[3]:


#***ISBN handling: Normalization, convertion to long number and conversion of raw sbn dift to dict with lon normalized dict

def removeSep(s, sep='-'):
    return ''.join(list(map(lambda x: x.strip(), s.split(sep))))

def normalizedISBN(s, sep='-'):
    return removeSep(s, sep=sep).upper().replace('O', '0')   #prevents interrupt when ISBN includes an O  or o instead of xero

def isbnConvert10to13(isbn, sep='-'):
    #Converts a 10 digit's ISBN to 13 digits. If illegal characters in ISBN, None is returned
    i=normalizedISBN(isbn, sep='-')
    if len(i)==10:
        i='978'+i[0:-1]   #Legg til 978 og Fjern kontrollnr
        #Finn nytt koontrollnr
        chsm=0
        for k in range(0,12,2):
            if i[k].isdigit():
                chsm+=int(i[k])
            else:
                return None
        #print(chsm)
        for k in range(1,12,2):
            #print(int(i[k]))
            if i[k].isdigit():
                chsm+=3*int(i[k])
            else:
                return None
        #ktrl er tallet som må til for å få summen chsm til multiplum av 10
        ktrl=0 if (chsm % 10) == 0  else 10-(chsm % 10)
        i+=str(ktrl)
    return i

def normISBNdict(isbndict):
    #Returns a normalized version of isbndict
    #isbndict is a mapping from raw isbns to a list of records
    #the isbn are normalized to 13 digit isbns with no separators
    #to be used as keys in the resulting dict
    normdict=dict()
    for k in isbndict.keys():
        nkey=isbnConvert10to13(k)
        if nkey is not None:
            if nkey in normdict.keys():
                normdict[nkey].extend(isbndict[k])
            else:
                normdict[nkey]=isbndict[k]
            normdict[nkey]=list(set(normdict[nkey]))
    return normdict    


# In[4]:


# Retrieve publication country from 260a, 264a or 773d
def getPublPlace(record):
    #returnerer en streng med navn på utgiversted, enten fra 260a, 264a eller 773d
    plname=''
    pf=record.get_fields('260')
    if pf != []:
        pl=pf[0].get_subfields('a')
        if pl!=[]:
            plname=pl[0]
    #try 264 if no result from 260
    if plname=='':
        pf=record.get_fields('264')
        if pf != []:
            pl=pf[0].get_subfields('a')
            if pl!=[]:
                plname=pl[0]
    if plname=='':
        plname=getPlaceIn773d(record)
    return plname.strip()

def getPlaceIn773d(record):
    plname=''
    pf=record.get_fields('773')
    if pf != []:
        pl=pf[0].get_subfields('d')    #place, publisher and date
        if pl!=[]:
            plname=pl[0].split(':')[0].strip()
            #partion based on comma: Only if some elements are numbers. Else the case may be e.g. Boston, Mass. which should be left unchanged
            comps=plname.split(',')
            #guesswork, but if digits, the second part is likely a year
            if len(comps)>1: 
                if comps[1].strip().isdigit()==True:
                    plname=comps[0]
                else:
                    plname=comps[0]+', '+comps[1]
    return plname.strip()


# In[ ]:


#Felt og delfelt
def copyField(field):
    #Returns a new field which is exactluy like field
    #Note: If field.subfields is assigned directly to the new field.subfields, the subfield property
    #      will  point to the same Named tuples ==> any changes in the copyy will affect the original
    subfieldList=[]
    for sf in field.subfields: 
        subfieldList.append(Subfield(sf[0], sf[1]))
    return Field(tag=field.tag, indicators= Indicators(field.indicator1, field.indicator2), subfields=subfieldList)

def deleteAll(field, subfieldTag):
    #Removes all occurrences of subfieldTag in field
    dtag=field.delete_subfield(subfieldTag)
    while dtag is not None:
        dtag=field.delete_subfield(subfieldTag)


# In[ ]:


#Utvalg av testrecords
def testrecords(records, k, fieldtags=[]):
    #Returns a list of k records from records, randomly selected
    #If fieldtags==[], the records are sampled from the whole list records
    #If a list of fieldtags are given, the sample is extracted from the union of all records in which any of the fieldtags occur
    baseSeq=[]
    if fieldtags==[]:
        baseSeq=records
    else:      
        for tg in fieldtags:
            baseSeq.extend(selectAssigned(records, tg))
        baseSeq=list(set(baseSeq))    #Fjern dubletter
    smpl=random.sample(baseSeq,k) if k<=len(baseSeq) else baseSeq
    return smpl

