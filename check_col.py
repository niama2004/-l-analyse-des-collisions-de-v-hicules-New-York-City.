import requests
r = requests.get('https://data.cityofnewyork.us/resource/bm4k-52h4.json', params={'$limit': 1})
print(list(r.json()[0].keys()))