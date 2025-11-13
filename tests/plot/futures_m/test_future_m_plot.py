

def test_plot_entries(futures_m_rendered):

    # orders = futures_m.build_orders()
    # stats = futures_m.back_test(orders)
    # fig = futures_m_rendered.plot_entries("2025-10-09", "2025-10-10 23:59")
    # fig = futures_m_rendered.plot_entries("2025-10-16 9:00", "2025-10-16 13:00")
    fig = futures_m_rendered.plot_entries("2024-06-10 21:00", "2025-06-07 21:00:00", show=['m1'])
    fig.show()