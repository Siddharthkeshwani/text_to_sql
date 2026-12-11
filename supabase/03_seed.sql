do $seed$
begin
    if exists (select 1 from demo.orders) then
        return;
    end if;

    insert into demo.categories(id, name) values
        (1,'Electronics'), (2,'Home & Kitchen'), (3,'Fashion'), (4,'Beauty'),
        (5,'Sports'), (6,'Toys'), (7,'Books'), (8,'Grocery')
    on conflict do nothing;

    insert into demo.products(id, sku, name, category_id, unit_price, unit_cost, stock_qty, is_active, created_at)
    select i, 'SS-' || lpad(i::text, 4, '0'), names[i], (i - 1) / 6 + 1, prices[i],
        round(prices[i] * (0.55 + (i * 11 % 26)::numeric / 100), 2),
        i * 19 % 370, i % 13 <> 0, date '2024-01-01' + i * 7
    from generate_series(1,48) as g(i)
    cross join (values (array[
        'Wireless Earbuds','Portable SSD 1TB','USB-C Charging Hub','Bluetooth Speaker','Mechanical Keyboard','HD Webcam',
        'Cast Iron Pan','Glass Storage Set','Burr Coffee Grinder','Linen Duvet Cover','Pour-over Kettle','Bamboo Cutting Board',
        'Canvas Sneakers','Merino Scarf','Everyday Denim','Cotton Crewneck','Rain Jacket','Leather Tote',
        'Mineral Sunscreen','Vitamin C Serum','Gentle Face Wash','Shea Hand Cream','Hydrating Mask','Cedar Cologne',
        'Yoga Mat','Resistance Band Set','Insulated Trail Bottle','Running Belt','Adjustable Dumbbell','Camping Lantern',
        'Wooden Train Set','Solar System Puzzle','Magnetic Tile Kit','Story Dice','Foam Glider','Watercolor Activity Set',
        'The Pantry Handbook','Small City Walks','Introduction to Astronomy','Gardening in Pots','Stories from the Coast','Drawing by Hand',
        'Single Origin Coffee','Smoked Almonds','Forest Honey','Jasmine Green Tea','Sourdough Crackers','Extra Virgin Olive Oil'
    ], array[
        69.95,99,39,55,125,48,42,29,105,149,84,32,78,55,92,36,129,110,19,32,15,12,24,65,
        39,29,24,18,160,34,65,22,48,18,14,25,26,19,32,24,17,28,19,9,13,12,7,18
    ])) as inventory(names,prices)
    on conflict do nothing;

    insert into demo.customers(id, full_name, email, phone, country, city, segment, signup_date)
    select i,
        (array['Avery','Amelia','Rohan','Mia','Jonas','Isabel','Aisha','Ethan','Lena','Zoe','Noah','Priya','Theo','Sofia','Leo','Maya'])[1 + i % 16]
        || ' ' ||
        (array['Morgan','Singh','Miller','Khan','Fischer','Reed','Roberts','Roy','Taylor','Wright','Mehta','Weber','Campbell','Patel','Hart','Martin','Ng','Meyer','Shah','Kim','Brown','Clark','Price','Wilson','Bose'])[1 + (i - 1) / 16],
        'customer' || i || '@shopsphere.example',
        '+1-202-555-' || (100 + (i - 1) % 100)::text || ' ext ' || ((i - 1) / 100 + 1)::text,
        (array['US','UK','India','Germany','Canada'])[1 + i % 5],
        (array['Chicago','London','Mumbai','Berlin','Toronto','Seattle','Manchester','Pune','Hamburg','Vancouver'])[1 + i % 10],
        case when i * 73 % 100 < 70 then 'consumer' when i * 73 % 100 < 92 then 'small_business' else 'enterprise' end,
        date '2021-01-01' + (i * 37 % 1460)
    from generate_series(1,400) as g(i)
    on conflict do nothing;

    insert into demo.orders(id, customer_id, order_date, status, channel, shipping_country, discount_pct)
    select i, c.id, date '2025-01-01' + day_offset,
        case when status_roll < 70 then 'delivered' when status_roll < 80 then 'shipped'
             when status_roll < 86 then 'paid' when status_roll < 90 then 'pending'
             when status_roll < 96 then 'cancelled' else 'returned' end,
        case when channel_roll < 55 then 'web' when channel_roll < 85 then 'mobile_app' else 'marketplace' end,
        c.country, (array[0,0,0,0,5,10,15,20])[1 + (i * 13 % 8)]
    from generate_series(1,3000) as g(i)
    cross join lateral (
        select case when i % 6 = 0 then 304 + i * 17 % 61
                    when i % 7 = 0 then 669 + i * 13 % 30
                    else (hashint4(i)::bigint & 2147483647) % 699 end::int as day_offset,
               (hashint4(i + 7000)::bigint & 2147483647) % 100 as status_roll,
               (hashint4(i + 12000)::bigint & 2147483647) % 100 as channel_roll
    ) as rolls
    join demo.customers c on c.id = 1 + (hashint4(i + 20000)::bigint & 2147483647) % 400
    on conflict do nothing;

    insert into demo.order_items(id, order_id, product_id, quantity, unit_price)
    select (o.id - 1) * 5 + n, o.id, p.id, 1 + (o.id * n + p.id) % 4, p.unit_price
    from demo.orders o
    cross join lateral generate_series(1, 1 + (hashint4(o.id + 40000)::bigint & 2147483647)::int % 5
        - case when o.id % 4 = 0 and (hashint4(o.id + 40000)::bigint & 2147483647)::int % 5 > 0 then 1 else 0 end) as g(n)
    join demo.products p on p.id = 1 + ((hashint4(o.id)::bigint & 2147483647) + n * 17) % 48
    on conflict do nothing;

    insert into demo.support_tickets(id, customer_id, order_id, priority, status, created_at, resolved_at)
    select i, o.customer_id, case when i % 8 = 0 then null else o.id end,
        (array['low','medium','medium','medium','high','urgent'])[1 + i % 6],
        (array['open','in_progress','resolved','resolved','closed'])[1 + i % 5],
        o.order_date + i % 9,
        case when i % 5 >= 2 then o.order_date + i % 9 + 1 + i % 12 end
    from generate_series(1,350) as g(i)
    join demo.orders o on o.id = 1 + i * 157 % 3000
    on conflict do nothing;
end
$seed$;

analyze demo.categories;
analyze demo.products;
analyze demo.customers;
analyze demo.orders;
analyze demo.order_items;
analyze demo.support_tickets;
