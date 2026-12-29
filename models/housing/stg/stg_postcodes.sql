select replace(pcds, ' ', '') as postcode, lad26cd as authority, lsoa21cd as lsoa
from {{ ref('raw_lookup') }}
where lad26cd is not null and lsoa21cd is not null
