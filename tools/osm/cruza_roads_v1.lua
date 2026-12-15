local roads = osm2pgsql.define_way_table(
    'cruza_osm_roads_20261214_v1',
    {
        { column = 'highway', type = 'text', not_null = true },
        { column = 'name', type = 'text' },
        { column = 'ref', type = 'text' },
        { column = 'surface', type = 'text' },
        { column = 'access', type = 'text' },
        { column = 'vehicle', type = 'text' },
        { column = 'motor_vehicle', type = 'text' },
        { column = 'oneway', type = 'text' },
        { column = 'junction', type = 'text' },
        { column = 'service', type = 'text' },
        { column = 'maxspeed', type = 'text' },
        { column = 'maxheight', type = 'text' },
        { column = 'maxweight', type = 'text' },
        { column = 'maxwidth', type = 'text' },
        { column = 'width', type = 'text' },
        { column = 'lanes', type = 'text' },
        { column = 'bridge', type = 'text' },
        { column = 'tunnel', type = 'text' },
        { column = 'tracktype', type = 'text' },
        { column = 'smoothness', type = 'text' },
        { column = 'lit', type = 'text' },
        { column = 'toll', type = 'text' },
        { column = 'motorroad', type = 'text' },
        { column = 'tags', type = 'jsonb' },
        { column = 'source_file', type = 'text', not_null = true },
        { column = 'geom', type = 'linestring',
          projection = 4326, not_null = true }
    }
)

function osm2pgsql.process_way(object)
    local tags = object.tags
    local highway = tags.highway

    if not highway then return end

    local geom = object:as_linestring()
    if geom:is_null() then return end

    roads:insert({
        highway = highway,
        name = tags.name,
        ref = tags.ref,
        surface = tags.surface,
        access = tags.access,
        vehicle = tags.vehicle,
        motor_vehicle = tags.motor_vehicle,
        oneway = tags.oneway,
        junction = tags.junction,
        service = tags.service,
        maxspeed = tags.maxspeed,
        maxheight = tags.maxheight,
        maxweight = tags.maxweight,
        maxwidth = tags.maxwidth,
        width = tags.width,
        lanes = tags.lanes,
        bridge = tags.bridge,
        tunnel = tags.tunnel,
        tracktype = tags.tracktype,
        smoothness = tags.smoothness,
        lit = tags.lit,
        toll = tags.toll,
        motorroad = tags.motorroad,
        tags = tags,
        source_file = 'peru-261214.osm.pbf',
        geom = geom
    })
end