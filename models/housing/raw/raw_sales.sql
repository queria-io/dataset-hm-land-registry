select * from read_csv('data/sales/*.csv', header=false, delim=',', quote='"',
    all_varchar=true, auto_detect=false, null_padding=true,
    columns={'id': 'VARCHAR', 'price': 'VARCHAR', 'transfer_date': 'VARCHAR', 'postcode': 'VARCHAR', 'kind': 'VARCHAR', 'new_flag': 'VARCHAR', 'duration': 'VARCHAR', 'paon': 'VARCHAR', 'saon': 'VARCHAR', 'street': 'VARCHAR', 'locality': 'VARCHAR', 'town': 'VARCHAR', 'district': 'VARCHAR', 'county': 'VARCHAR', 'category': 'VARCHAR', 'status': 'VARCHAR'})
