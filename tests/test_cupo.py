from agrupador.cupo import decidir


def test_con_cupo_de_sobra_todo_prendido():
    assert decidir(2000) == (600, False)


def test_las_fichas_se_achican_cerca_del_limite():
    assert decidir(4800) == (200, False)


def test_arriba_de_las_fichas_solo_queda_el_juez():
    assert decidir(5500) == (0, False)


def test_arriba_del_juez_sin_respaldo():
    assert decidir(7000) == (0, True)


def test_sin_dato_no_hay_fichas_y_el_juez_sigue():
    assert decidir(None) == (0, False)
