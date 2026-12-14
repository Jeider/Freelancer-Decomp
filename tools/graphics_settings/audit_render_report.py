"""Reproducible source inventory and offline renderer audit report; read-only game access."""
from pathlib import Path
import datetime, hashlib, html, json, re

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/graphics_settings/render_audit'
GAME = Path('D:/Games/FL_MOD')

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def ref(path, token):
    text = (ROOT / path).read_text(encoding='utf-8-sig', errors='replace')
    assert token in text, (path, token)
    line = text[:text.index(token)].count('\n') + 1
    return {'path': str(ROOT / path), 'line': line, 'token': token}

findings = [
    dict(id='R01', priority='P1', status='Измерено', kind='CPU / временная память',
         title='Повторный подбор материалов остался в других ветках',
         detail='После исправления BretonBarRelief остаётся второй цикл в SetRoomMaterial: семь вариантов hispahic/ispahic собираются строками на каждом вызове. Он выполняется и для бретонского рельефа, хотя затем результат заменяется BretonRelief. С реальными 4370 профилями стенд насчитал 70–77 аллокаций на материал этой ветки. Общий RH-путь делает 13–18, волосы — 6, нормали кораблей — 6, поверхность планет — 19. Это освобождаемые временные данные, не утечка VRAM. Материалы повторно классифицируются и при проходах теней. FRPRoomMaterialScope вызывает SetRoomDetail и сброс даже вне комнат; пустой сброс тоже выделяет память в текущей сборке.',
         fix='Сначала убрать цикл строк Гаваны из бретонской ветки, сравнивать диапазоны символов. Затем подготовить неизменяемые признаки материала при загрузке. Кэш результата должен учитывать материал+текстуру+контекст комнаты/корабля/солара, поколение профилей и настройки; указатель без контроля срока жизни недостаточен. Динамические параметры освещения, расстояния, fade и качества оставлять на кадр.',
         validation='Повторить счётчик аллокаций и эквивалентность классификации на всех профилях. Проверить Deck RH, Havana/Cadiz, Breton, персонажей, корабли/солары и теневые проходы в реальных кадрах. Не умножать микротест на все 1146 старых вызовов: среди них есть дешёвые сбросы.',
         refs=[ref('src/RP9/RP9RoomMaterials.inl','for (const char* S : {"08"'),ref('src/include/render/RoomMaterialScope.h','SetRoomMaterial'),ref('src/RP9/RP9Ex.cpp','const std::string Lower = LowerString(Ex->PlanetName)')]),
    dict(id='R02', priority='P1', status='Воспроизведено', kind='Кэш / корректность / CPU-память',
         title='Профиль кольца переживает текстуру и применяется к другой текстуре',
         detail='RingProfiles хранит ключ из адреса D3D-текстуры и UV. После освобождения 64 текстур остались 64 профиля (минимум 64 КиБ float-данных плюс строки и узлы). ExReleaseAllGpu их не очищает. Стенд получил повторно использованный адрес: новая текстура имела alpha=0, а кэш вернул alpha=1. Это уже доказанная ошибка данных, способная влиять на перекрытие солнца кольцом. Полный деструктор Ex удалит контейнер; потерянные профили накапливаются до этого момента. Большой постоянной нагрузки GPU это само по себе не объясняет.',
         fix='Привязать профиль к идентичности/поколению текстурного ресурса и удалять при выгрузке, а не только при уничтожении pipeline. Добавить ограничение размера и очистку на смене системы/перезагрузке ресурсов. Ключ также должен учитывать влияние RingOpacity. Не удерживать все старые GPU-текстуры через AddRef ради защиты адресов.',
         validation='Повторить тест с противоположной alpha на повторно использованном адресе, циклы смены систем/текстур и повторной загрузки настроек; профиль новой текстуры должен быть 0, число старых записей — возвращаться к исходному.',
         refs=[ref('src/RP9/RP9Ex.cpp','const std::vector<float>* FDirectX9::ExRingProfile'),ref('src/RP9/RP9Ex.h','RingProfiles;')]),
    dict(id='R03', priority='P2', status='Подтверждено кодом', kind='CPU / аллокации кадра',
         title='Контейнеры астероидов, теней и атмосфер пересоздаются каждый кадр',
         detail='ProceduralAsteroidClientBeginVisuals очищает std::set DrawnVisuals, затем каждый видимый серверный астероид вставляется заново. Локальный changes-вектор забирает Changes; при изменениях его память выделяется заново. Список Casters и Fixed/Live в сборе теней — локальные векторы, а G_ShadowSolarCasters очищается и набирается вновь. CompositePlanetAtmospheres меняет местами очередь с пустым локальным вектором и уничтожает ёмкость в конце вызова. Это освобождаемая память; масштаб затрат зависит от сцены и количества объектов, время кадра пока не измерено.',
         fix='Использовать переиспользуемые векторы/сортированные ID или метки номера кадра. Сохранять ёмкость очереди атмосфер. Не удерживать указатели на уничтоженные объекты; очищать при смене мира. Для теней отделить изменение списка от изменения трансформаций.',
         validation='Сравнить allocation/frame и CPU в om15, ku_tgk и у большой станции, стоя и в движении. Обязательно проверить возврат прокси при culling серверного объекта, уничтожение и переход между системами.',
         refs=[ref('src/freelancer/Client/procedural_asteroid_client.cpp','void ProceduralAsteroidClientBeginVisuals'),ref('src/freelancer/Client/procedural_asteroid_mesh.inl','std::vector<P::Key> changes'),ref('src/freelancer/Client/space_scene_obj_draw.cpp','std::vector<Caster> Casters;'),ref('src/RP9/RP9AtmosphereScene.inl','Draws.swap(E->AtmosphereDraws)')]),
    dict(id='R04', priority='P2', status='Кандидат на замер', kind='CPU/GPU синхронизация',
         title='Обновление размещений астероидов использует managed VB без потокового режима',
         detail='UpdateExVertexBuffer блокирует D3DPOOL_MANAGED буфер с флагом 0, затем копирует те же данные в CPU-копию. PrepareLocalLods при изменении камеры/ревизии перебирает все размещения и при изменении группы загружает всю её запись. Изменившиеся прокси/свободное вращение могут инвалидировать группу и на стоящем корабле. Геометрия и индексные буферы уже постоянные; утверждать, что они пересоздаются каждый кадр, было бы неверно. Наличие ожидания GPU на Lock ещё не измерено.',
         fix='Измерить число Lock, диапазоны байт, причины обновления и длительность. Если подтвердится — сделать отдельный потоковый буфер размещений с корректными DISCARD/NOOVERWRITE и восстановлением после device reset; статичные VB/IB не менять. Разделить обновление позы и смену LOD.',
         validation='Стенд busy-buffer плюс живая статистика в двух астероидных системах; неизменный кадр не должен заново загружать размещения. Сохранить плавные переходы, вращение, исключения и возврат из физики в прокси.',
         refs=[ref('src/RP9/RP9Ex.cpp','GENRESULT DACOM_API FDirectX9::UpdateExVertexBuffer'),ref('src/freelancer/Client/asteroid_lod_batches.inl','bool PrepareLocalLods'),ref('src/freelancer/Client/procedural_asteroid_client.cpp','if(dt>0)for(auto key:f.FreeSpin)')]),
    dict(id='R05', priority='P2', status='Измерено / код', kind='CPU / настройки',
         title='Проход атмосфер каждый кадр обращается к Win32 INI API',
         detail='BeginPlanetAtmosphereScene вызывает ReadShadowSetting("planet_atmosphere"), который каждый раз строит путь и вызывает GetPrivateProfileStringA. Стенд измеряет этот реальный вход с готовыми шейдерами; около 0,04 мс/вызов, а не несколько миллисекунд. Это не доказательство физического чтения с диска на каждом кадре: Windows может кэшировать файл. Common::NomadConfig имеет собственный кэш с проверкой раз в секунду, но создаёт строковый ключ и берёт mutex; RP9 этот кэш здесь обходит.',
         fix='Хранить авторское значение и применять быстрый Rp9UserGraphics; обновлять авторское значение при явном событии reload. Для Common горячие ключи переводить в подготовленные числовые настройки с поколением, сохранив hot reload.',
         validation='Счётчик обращений к INI в прогретом кадре должен стать нулевым; изменение пользовательского качества и редактирование конфига должны продолжать работать.',
         refs=[ref('src/RP9/RP9AtmosphereScene.inl','ReadShadowSetting("planet_atmosphere"'),ref('src/RP9/RP9Ex.cpp','float ReadShadowSetting('),ref('src/Common/nomad_config.cpp','std::string Name = Section')]),
    dict(id='R06', priority='P2', status='Подтверждено кодом', kind='Ресурс при ошибке',
         title='При неудачной компиляции composite чёрной дыры теряется handle программы',
         detail='CreateExProgram добавляет объект в Ex->Programs и возвращает handle даже при ошибке компиляции — для возможности reload. В ветке PSComposite чёрной дыры удаляется половинный render target, но G_Composite обнуляется без DestroyExProgram. Программа и ссылка на FileSystem остаются у pipeline до ExDestroyAll. Попытка ограничена G_HalfTried; это не ежекадровый бесконечный рост. Штатное успешное выполнение эту ветку не задевает.',
         fix='Перед обнулением G_Composite уничтожить возвращённый handle. Проверить одинаковый контракт на всех фабриках программ; успешные и оставленные для hot reload программы не удалять преждевременно.',
         validation='Fault injection: отсутствующий/битый PSComposite. После fallback число Programs и ссылок FileSystem должно вернуться к исходному; обычный fallback должен сохранить изображение.',
         refs=[ref('src/freelancer/Client/black_hole_visual.cpp','Ex->DestroyExTexture(G_Half); G_Half=nullptr; G_Composite=nullptr;'),ref('src/RP9/RP9Ex.cpp','Ex_->Programs.push_back(Program);')]),
    dict(id='R07', priority='P3', status='Подтверждено кодом; эффект не измерен', kind='CPU-кэш',
         title='Реестр пыли планетарных колец не удаляет невиденные записи',
         detail='G_Rings привязан к Universe::IZone*. FieldDustForget удаляет только обычное поле из G_Fields. Для колец bSeen прекращает рисование, но не удаляет запись; G_Rings.clear есть только в FieldDustShutdown. Поэтому после посещения новых колец остаются небольшие CPU-записи, а последующие кадры обходят и их. GPU-буферов в FDustField нет. Возможность повторного использования IZone-адреса отдельно не воспроизведена.',
         fix='Удалять запись вместе с владельцем кольца или очищать реестр при смене системы; использовать идентичность мира. Не удалять запись после одного невидимого кадра, чтобы не перестраивать поле при каждом повороте.',
         validation='Маршрут через несколько систем с кольцами и возврат; размер реестра должен зависеть от живых колец, а не всей истории путешествия.',
         refs=[ref('src/freelancer/Client/field_dust.cpp','bool FieldDustRingUpdate'),ref('src/freelancer/Client/field_dust.cpp','for (auto& Item : G_Rings)')]),
    dict(id='R08', priority='P3 / только при включении', status='Измерено; сейчас выключено', kind='CPU / временная память',
         title='Объёмные ALE-лучи дорого перестраивают трубку',
         detail='Rp9BeamMesh::Build создаёт вектор на каждое кольцо, повторно считает sin/cos и разворачивает индексы в полный список вершин. На тестовой кривой из 16/64 точек — около 0,7/2,9 мс CPU, 1246/5098 аллокаций, суммарно 1,93/8,03 МиБ выделений на сборку. Это сумма выделенных байт, не пиковая память и не утечка. У пользователя beam_volume_nodes пуст, поэтому эта ветка сейчас не объясняет просадки.',
         fix='До включения на массовых эффектах переиспользовать scratch-буферы, предвычислить окружность, хранить индексированную топологию и выбирать сегментацию по размеру на экране.',
         validation='Кривые/прямые лучи, камера внутри, закрытые торцы, цвет и UV; профиль CPU+upload на реальной длине следов. Не включать эффект глобально для проверки.',
         refs=[ref('src/RP9/RP9BeamMesh.h','std::vector<Vertex> current;'),ref('src/RP9/RP9VolumeBeam.inl','auto vertices=Rp9BeamMesh::Build'),ref('src/Alchemy/alchemy_appearances.cpp','bool FLBeamAppearance::DrawVolume()')]),
    dict(id='R09', priority='P3', status='Подтверждено кодом', kind='Мелкие расходы / аварийный путь',
         title='Другие повторные операции в материальных маршрутах',
         detail='SurfaceQualityPs выбирается через форматирование указателя и качества в строку; строка формируется даже в максимальном режиме, где lookup не нужен. NomadSurfaceProfile/NomadEnergyProfile иногда вычисляются дважды. NomadEnergy создаёт/удаляет полный state block на каждую подходящую поверхность. При ошибке подготовки только RoomSkinVs нет отдельного failed-флага — возможны повторные компиляции на следующих skinned draws. Основные surface/planet/nebula shader failures защищены флагами и обычно не повторяются каждый кадр.',
         fix='Числовой ключ варианта/массив вместо sprintf, однократная классификация, переиспользуемый state block с правильным Capture/Apply. Отдельный failed-флаг skinned shader с повторной попыткой только после reload/reset.',
         validation='Измерять число компиляций, CreateStateBlock и state calls. Проверить все material variants и shader-failure fallback. Не менять ABI стандартных контейнеров между DLL.',
         refs=[ref('src/RP9/RP9Ex.cpp','char QualityKey[80]'),ref('src/RP9/RP9NomadEnergy.inl','Device_->CreateStateBlock'),ref('src/RP9/RP9RoomMaterials.inl','if (Skin && !E->RoomSkinVs)')]),
]

coverage = [
    ('RP9: ресурсные фабрики, проходы, reset и shutdown', 'Ручная проверка владения + 128 циклов RT/volume/VB/IB. В проверенных штатных парах рост handle не обнаружен; аварийные ветки не исчерпаны.', ['src/RP9/RP9Ex.cpp','src/RP9/RP9Ex.h','src/RP9/RP9.cpp','src/RP9/RP9MeshInstances.h']),
    ('Материалы баз и персонажей', 'Измерены реальные селекторы; R01. Текстуры лениво загружаются с Tried и room-owner lifetime; это не загрузка на каждом draw.', ['src/RP9/RP9RoomMaterials.inl','src/include/render/RoomMaterialScope.h','src/Shading/Material.cpp','src/RP9/RP9RoomCpuProfile.h']),
    ('Корабли, солары, скалы, Nomad, лёд', 'Подбор и профили рассмотрены; R01/R09. ShipNormalMaps прогревается один раз, очищается ExShipNormalsRelease. RockTextureName использует стековый буфер и двоичный поиск.', ['src/RP9/RP9ShipNormals.inl','src/RP9/RP9RockNormals.inl','src/RP9/RP9NomadEnergy.inl','src/include/render/RockTextures.h','src/include/render/NomadSurfacePolicy.h','src/include/render/NomadEnergyPolicy.h']),
    ('Анимация персонажей, LOD, волосы', 'G_HairMeshes, G_HairStates и G_CharacterQuality удаляются по сроку жизни mesh/holder/instance. Динамические LOD имеют два camera-state; не растут по каждому кадру.', ['src/Deformable2/Deformable2.cpp','src/Deformable2/CharacterQuality.inl','src/Deformable2/HairMotion.h']),
    ('Астероиды: дальние/ближние прокси, серверный переход, LOD', 'Постоянная геометрия, IB и placements; R03/R04. LocalSlots сбрасывается на смене ячейки, Fields/Objects — на смене системы; FarRocksForget освобождает поле.', ['src/freelancer/Client/far_rocks.cpp','src/freelancer/Client/procedural_asteroid_client.cpp','src/freelancer/Client/procedural_asteroid_mesh.inl','src/freelancer/Client/asteroid_lod_batches.inl']),
    ('Тени комнат и космоса, сбор источников/объектов', 'Карты переиспользуются, release найден. Списки объектов R03; высокая VRAM 8K — отдельный ограниченный расход. Room shadows использует одну карту на все проходы.', ['src/RP9/RP9RoomShadows.inl','src/freelancer/Client/space_scene_obj_draw.cpp','DATA_EXTRA/SHADERS/local_shadow.hlsl','DATA_EXTRA/SHADERS/room_shadow.hlsl']),
    ('Планеты, атмосферы, кольца, проявление солнца', 'R01/R02/R05. AtmosphereDraws имеет dedup и scissor, occluders ограничены 32. Sun fade maps удаляются в уничтожении StarSphere. Проверка корректности кэша колец воспроизведена.', ['src/RP9/RP9AtmosphereScene.inl','src/RP9/RP9PlanetQuality.h','src/freelancer/Client/star_sphere.cpp','DATA_EXTRA/SHADERS/planet_atmosphere.hlsl','DATA_EXTRA/SHADERS/planet_surface.hlsl','DATA_EXTRA/SHADERS/solar_rays.hlsl','DATA_EXTRA/SHADERS/solar_corona.hlsl']),
    ('Туманности и композитинг', 'Программы/noise не пересоздаются каждый кадр. Общий target готовится один раз на кадр по GEntries[0], а не на каждую видимую туманность. Raymarch ограничен budget/steps и early-out; тяжёлая ветка восстановления глубины содержит 36 дополнительных поисковых точек.', ['src/freelancer/Client/nebula_volume.cpp','DATA_EXTRA/SHADERS/nebula_volume.hlsl','DATA_EXTRA/SHADERS/nebula_composite.hlsl']),
    ('Пыль полей, кольца и space haze', 'Обычные поля имеют Forget; кольца R07. Программы/targets освобождаются Shutdown, создание защищено Tried/Failed.', ['src/freelancer/Client/field_dust.cpp','src/freelancer/Client/space_haze.cpp']),
    ('Чёрные дыры и аномалии', 'Основные программы, RT/noise/capture освобождаются. Состояния удаляются Forget и RenderShutdown. Один ошибочный путь R06.', ['src/freelancer/Client/black_hole_visual.cpp','DATA_EXTRA/SHADERS/black_hole.hlsl']),
    ('Трейдлейн, jumpgate/jumphole, гиперпереход', 'Фабрики и shutdown рассмотрены, эффекты имеют owner/forget. Failed shader handles в большинстве маршрутов сохраняются для reload или явно удаляются. Новая постоянная утечка в этих штатных маршрутах не установлена.', ['src/freelancer/Client/tradelane_visual.cpp','src/freelancer/Client/jumpgate_visual.cpp','src/freelancer/Client/jumphole_visual.cpp','src/freelancer/Client/gate_tunnel.cpp','src/freelancer/Client/jump_cloud.inl','src/freelancer/Client/jump_travel_prototype.inl']),
    ('Cloak, engine heat, ship warp', 'Переиспользуются scene-copy targets. Cloak удаляет неиспользованные mesh buffers. Несколько одновременно активных эффектов могут делать отдельные полноэкранные копии, но это не утечка.', ['src/freelancer/Client/cloak_visual.cpp','src/freelancer/Client/engine_heat_visual.cpp','src/freelancer/Client/ship_warp_visual.cpp']),
    ('ALE, обычные частицы и объёмные лучи', 'Проверены новые soft/opacity/volume scopes, R08. Простые ribbon/billboard пути не следует путать с выключенным tube renderer.', ['src/Alchemy/alchemy_appearances.cpp','src/RP9/RP9VolumeBeam.inl','src/RP9/RP9BeamMesh.h']),
    ('HUD, AA, gamma и color grading', 'HudTilt использует один RT; Shutdown удаляет его и программу. SMAA targets меняются по разрешению, материалы/lookup повторно не загружаются без причины. Каждый отдельный full-screen pass остаётся расходом fill-rate.', ['src/freelancer/Client/hud_tilt.cpp','src/freelancer/Client/screen_quad_state.cpp','src/RP9/ColorGradeShader.h']),
    ('BaseNeural / supersampling', 'ComPtr/Stop/Reset очищают ресурсы. Supersample 2× даёт 4× пикселей. Нейросетевой режим синхронно ждёт результат отдельного процесса после прогрева: bounded timeout по умолчанию 50 мс, это возможный stall только при включённом режиме. Здесь он не запускался.', ['src/BaseNeuralBridge/bridge.cpp','src/BaseNeuralBridge/feed_client.cpp','src/RP9/BaseNeuralSupersample.h','src/freelancer/Client/base_neural_render.cpp']),
    ('Шейдерный кэш, прогрев, анимация окна, hot reload', 'Сохранение/чтение bytecode находится на prepare/compile пути. Blocking GPU fence — в прогреве, не обычном таймере кадра. Hot reload проверяет файлы раз в секунду. Animation ресурсы управляются COM/Stop; не работают во время полёта.', ['src/RP9/RP9ShaderCache.h','src/RP9/RP9ShaderWarmup.h','src/RP9/RP9ShaderStartup.h','src/RP9/RP9StartupAnimation.h','src/freelancer/Client/render_ex.cpp']),
    ('Диагностика и кэш D3D-вызовов', 'GPU timestamps используют кольцо фиксированного размера, GetData без FLUSH и без ожидания. Room CPU timers — QPC, без записи на диск. state_cache=0 и surface_instancing=0 в установленном nomad_legacy_engine.ini; скрыто включать их нельзя, особенно после прежних графических регрессий.', ['src/RP9/RP9DeviceCallCache.h','src/RP9/RP9RoomCpuProfile.h','src/Common/nomad_config.cpp','src/RP9/RP9UserGraphics.h']),
    ('Нативный render manager / диспетчеризация', 'Проверены сроки жизни archetype/instance и связи с обновлёнными материалами; нативные контейнеры всей игры не подвергались полному memory-sanitizer прогону.', ['src/RendComp/RenderManager.cpp','src/Shading/MaterialBatcher.cpp','src/freelancer/Client/scene_render_registry.cpp']),
]

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    checks = json.loads((OUT / 'checks.json').read_text())
    assert checks['fixture'] == sha(ROOT / 'tools/graphics_settings/audit_render.cpp'), 'Rerun the changed fixture'
    assert checks['measurement'] == sha(OUT / 'measure.log')
    build = json.loads((OUT / 'build.json').read_text())
    for path, digest in build['sources'].items():
        assert sha(ROOT / path) == digest, ('Renderer changed after benchmark', path)
    measured = []
    log = (OUT / 'measure.log').read_text(errors='replace')
    for name, ns, allocs, size, n in re.findall(r'BENCH (\S+)\s+ns/call=([\d.]+) allocs/call=([\d.]+) bytes/call=([\d.]+) n=(\d+)', log):
        measured.append(dict(name=name, ns=float(ns), allocations=float(allocs), bytes=float(size), calls=int(n)))
    files=set()
    for folder in ('src/RP9','src/Shading','src/Deformable2','src/BaseNeuralBridge','src/RendComp','src/include/render','DATA_EXTRA/SHADERS'):
        files.update(p for p in (ROOT/folder).rglob('*') if p.suffix in ('.cpp','.h','.inl','.hlsl','.hlsli'))
    files.update(ROOT/path for _,_,paths in coverage for path in paths)
    patterns={
        'allocation_or_container':r'\bnew\b|\bmalloc\(|std::(?:string|vector|map|set|unordered_map|unordered_set)',
        'gpu_create':r'Create(?:Ex|Texture|VolumeTexture|VertexBuffer|IndexBuffer|StateBlock|Query|DepthStencil|RenderTarget)',
        'lifetime':r'\bRelease\(|\bReset\(|\bdelete\b|DestroyEx|\.erase\(|\.clear\(',
        'io_or_wait':r'GetPrivateProfile|\bfopen|GetRenderTargetData|GetFrontBufferData|GetData\(|WaitFor|\bSleep\(',
        'shader_loop':r'\[loop\]|\[unroll\]|\bfor\s*\(|\bwhile\s*\('
    }
    inventory=[]
    for p in sorted(files):
        assert p.is_file(),p
        lines=p.read_text(encoding='utf-8-sig',errors='replace').splitlines()
        matches={key:[i for i,line in enumerate(lines,1) if re.search(pattern,line)] for key,pattern in patterns.items()}
        inventory.append(dict(path=str(p),sha256=sha(p),lines=len(lines),candidate_lines=matches))
    config={}
    for path in (GAME/'bin/nomad_legacy_engine.ini',GAME/'DATA_EXTRA/VOLUMETRIC/volumetric.ini',GAME/'DATA_EXTRA/ROOM_MATERIALS/profiles.txt'):
        config[str(path)]=sha(path)
    data=dict(date=datetime.datetime.now().isoformat(timespec='seconds'),findings=findings,coverage=coverage,benchmarks=measured,
              inventory=inventory,config_hashes=config,checks=checks,
              limits=['No live game was running or launched. No installed binary, shader, settings or assets changed.',
                      'CPU timings are five-round medians of warmed offline calls with an allocation counter, not frame times.',
                      'The standalone fixture uses authored/default graphics values, not a loaded game preference session. Driver-internal allocations are not counted by this C++ operator-new counter.',
                      'Handle-cycle checks do not constitute a driver VRAM or COM-reference leak scan.',
                      'Synthetic beam curves are opt-in and not active in the installed empty beam_volume_nodes filter.',
                      'Inventory matches are candidates, not proof of problems or line-by-line manual review.',
                      'No exhaustive fault injection, long multi-system soak, driver capture or GTX 1060 measurement was performed.'])
    (OUT/'audit.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    e=html.escape
    sections=[]
    for f in findings:
        evidence=''.join('<li><code>'+e(r['path'])+':'+str(r['line'])+'</code><br>'+e(r['token'])+'</li>' for r in f['refs'])
        sections.append(f'<article><h2>{e(f["id"])} · {e(f["title"])}</h2><p class="tag">{e(f["priority"])} · {e(f["status"])} · {e(f["kind"])}</p><p>{e(f["detail"])}</p><p><b>Исправление:</b> {e(f["fix"])}</p><p><b>Приёмка:</b> {e(f["validation"])}</p><details><summary>Места в исходниках</summary><ul>{evidence}</ul></details></article>')
    rows=''.join(f'<tr><td>{e(b["name"])}</td><td>{b["ns"]/1000:.3f}</td><td>{b["allocations"]:.0f}</td><td>{b["bytes"]:.0f}</td></tr>' for b in measured)
    coverage_rows=''.join('<tr><td>'+e(title)+'</td><td>'+e(note)+'<details><summary>Файлы</summary>'+''.join('<div><code>'+e(str(ROOT/p))+'</code></div>' for p in paths)+'</details></td></tr>' for title,note,paths in coverage)
    head='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>Аудит обновлённого рендера</title>
<style>body{max-width:1100px;margin:36px auto;padding:0 24px;font:16px/1.55 system-ui;color:#dce4ee;background:#14191f}h1,h2{line-height:1.2}h2{font-size:21px}article,section{background:#1d252f;padding:22px;margin:20px 0;border-radius:9px}.tag{color:#f7ca77}code{overflow-wrap:anywhere;font-size:13px}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:9px;border-bottom:1px solid #3c4753;text-align:left;vertical-align:top}summary{cursor:pointer;color:#9bc7ff}.note{border-left:4px solid #e2ba71;padding-left:15px}pre{white-space:pre-wrap;font-size:13px}</style>
<h1>Аудит обновлённого рендера · 28 ноября 2026</h1>
<p>Найдены повторные расходы CPU, ошибки срока жизни кэшей и один потерянный handle при отказе шейдера. Постоянная утечка GPU-ресурсов в проверенных штатных циклах не воспроизведена. Анализ охватывает материалы, комнаты, персонажей, космос, тени, астероиды, туманности, планеты, эффекты и постобработку.</p>
<p class="note">Это аудит, не выпуск исправлений. Игра не запускалась, установленные файлы и визуальные настройки не менялись. Измерения получены автономно на настоящих реализациях RP9; долгий полёт, все ошибочные пути драйвера и GTX 1060 не проверены. По этому отчёту нельзя обещать отсутствие всех утечек или конкретный прирост FPS.</p>'''
    cost='''<section><h2>Тяжёлые расходы, которые не являются утечкой</h2>
<p><b>Тени 8K:</b> 8192² × 4 байта = 256 МиБ на одну R32F-карту. Near + общая depth 8K + far 4K дают около 576 МиБ. Дополнительная near-карта движущихся объектов и static cache 4K могут довести сумму до 896 МиБ. Это расчёт полезного объёма при этих размерах, без накладных расходов драйвера; фактическое пользовательское качество/ветки могут снижать размеры. Карты переиспользуются, а не копятся каждый кадр. Комнатные тени имеют отдельные 1024² map+depth, около 8 МиБ всего.</p>
<p><b>Туманности:</b> raymarch и его тени остаются значимой GPU-работой. В composite есть условный поиск 6×6 для восстановления глубины маленьких/дизерингованных объектов. Он добавлен против видимых ранее пятен; убирать его без сравнительного кадра нельзя. Проверка ресурсов не показала обязательной пересборки noise/RT каждый кадр. Стоимость на GTX 1060 здесь не измерялась.</p>
<p><b>Экранные эффекты:</b> cloak, engine heat, black hole и warp могут копировать один и тот же размер кадра в разные targets. Одна RGBA8-копия 2560×1440 — около 14,1 МиБ; при 144 FPS — около 1,98 ГиБ/с полезных данных на копию, без учёта чтения+записи и остальных проходов. Объединять снимки можно только при одинаковом моменте композиции.</p>
<p><b>Нейросетевая база:</b> при включении BaseNeural рабочий кадр может ждать ответ helper-процесса/fence до заданного deadline (по умолчанию 50 мс). Это намеренная синхронизация и отдельный кандидат на анализ задержки. Supersampling 2× увеличивает число пикселей в 4 раза. Эти режимы в ходе аудита не включались.</p>
<p><b>Нормали и кэш:</b> карты ShipNormalMaps предзагружаются и живут до Release; CPU-копии Ex buffers и volume texels нужны для восстановления устройства. Их дублирование увеличивает базовый расход памяти, но само по себе не доказывает утечку. Строковый SurfaceQualityPs ограничен числом вариантов и очищается при release устройства.</p>
<p><b>Отключённые оптимизации:</b> в установленном nomad_legacy_engine.ini state_cache=0 и surface_instancing=0. Возможность экономии D3D-вызовов есть, однако переключать их вслепую после прежних артефактов нельзя: нужны проверки восстановлений state после каждого нестандартного прохода.</p></section>'''
    order='''<section><h2>Порядок дальнейшей работы</h2><ol>
<li>Убрать R01 без изменения изображения; затем вынести общие признаки материалов из draw. Не менять _ITERATOR_DEBUG_LEVEL изолированно: это часть ABI DLL. В текущей сборке даже короткие STL-строки создают служебные аллокации, что подтверждено счётчиком.</li>
<li>Исправить жизненный цикл профилей колец R02 и потерянный shader handle R06, добавить повторный вход/ошибочные ветки к проверкам.</li>
<li>Переиспользовать контейнеры R03 и настройки R05. Проверить с живым счётчиком allocations/frame, не только микротестом.</li>
<li>Измерить Lock/upload и причины перестроения LOD-групп R04 в om15 и ku_tgk. После этого выбирать механизм потоковой передачи данных.</li>
<li>Отдельный GPU-проход: timestamp-пары для теней, прокси, raymarch, composite, атмосферы и каждого scene-copy. На одном кадре сравнить изолированные отключения, не менять сразу несколько эффектов.</li>
<li>Длительная проверка: 20–30 переходов база↔космос и между системами с кольцами/туманностями. Считать живые handles/COM owners, cache entries, private bytes и VRAM. Сравнивать после возврата в ту же сцену, а не только рост после посещения нового контента.</li>
</ol><p>Исправление CPU-аллокаций не требует понижать плотность астероидов, разрешение текстур или переделывать принятый туман/ореолы. Связь прежних просадок GTX 1060 именно с найденным Deck-селектором правдоподобна, но без замера на той машине не доказана.</p></section>'''
    body=head+''.join(sections)+cost+f'<section><h2>Микрозамеры</h2><p>20 000 вызовов × 5 раундов; медиана прогретого CPU-вызова. Для beam — 100 × 5. Release x86 /O2 /MD, ABI _ITERATOR_DEBUG_LEVEL=1. Счётчик operator new добавляет небольшую стоимость; байты означают суммарные выделения за вызов, не утечку и не пиковую память. Никаких пикселей планет при замере селекторов не рисуется.</p><table><tr><th>Маршрут</th><th>мкс/вызов</th><th>Аллокаций</th><th>Байт</th></tr>{rows}</table></section>'
    body+=f'<section><h2>Покрытие проверки</h2><p>{len(coverage)} групп ручного разбора; поисковый инвентарь — {len(inventory)} файлов, {sum(x["lines"] for x in inventory):,} строк. Матчи поиска не равны найденным ошибкам. Полный список и хеши — audit.json.</p><table><tr><th>Участок</th><th>Результат и ограничения</th></tr>{coverage_rows}</table></section>'+order
    body+='<section><h2>Воспроизведение и доказательства</h2><pre>'+e('cd /d '+str(ROOT)+'\npython -B tools/graphics_settings/audit_render.py build\npython -B tools/graphics_settings/audit_render.py check\npython -B tools/graphics_settings/audit_render_report.py')+'</pre><p>Сборка и нативные тесты работают на отдельном невидимом рабочем столе. Точка входа установки отсутствует.</p>'
    body+='<pre>'+e(log)+'</pre><p>Полный путь отчёта: <code>'+e(str(OUT/'index.html'))+'</code></p></section></html>'
    (OUT/'index.html').write_text(body,encoding='utf-8')
    print(json.dumps({'findings':len(findings),'coverage_groups':len(coverage),'inventory_files':len(inventory),'benchmarks':len(measured),'report':str(OUT/'index.html')},ensure_ascii=False))

if __name__=='__main__':main()
