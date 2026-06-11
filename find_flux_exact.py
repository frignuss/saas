import json
with open('models.json', 'r') as f:
    data = json.load(f)
for m in data['data']:
    if 'forest' in m['id'].lower() or 'flux' in m['id'].lower() or 'image' in m['name'].lower():
        print(f"ID: {m['id']} | Name: {m['name']}")
