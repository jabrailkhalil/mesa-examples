"""Event-driven heating and cooling in one room."""

from importlib.util import find_spec
from math import isfinite

from mesa import Agent


def check_limits(low, high):
    """Keep the two switches apart so they cannot fire at the same time."""
    if not (isfinite(low) and isfinite(high) and low < high):
        raise ValueError("The heater must turn on below its switch-off temperature.")


if find_spec("mesa.experimental.continuous_values"):
    from mesa.experimental.continuous_values import ContinuousValue

    class Room(Agent):
        """Switch the temperature's rate at the two thermostat limits."""

        def __init__(self, model):
            super().__init__(model)
            s = model.scenario
            rate = (
                s.heating_rate
                if s.initial_temperature <= s.heat_on_temp
                else s.cooling_rate
            )
            self._temperature = ContinuousValue(self, s.initial_temperature, rate)
            self._on = self._temperature.when_below(s.heat_on_temp, self.start_heating)
            self._off = self._temperature.when_above(s.heat_off_temp, self.stop_heating)

        def start_heating(self):
            self._temperature.rate = self.model.scenario.heating_rate

        def stop_heating(self):
            self._temperature.rate = self.model.scenario.cooling_rate

        def set_limits(self, low, high):
            """Move both switches. Mesa schedules any resulting change at this time."""
            check_limits(low, high)
            self._on.limit = low
            self._off.limit = high

        @property
        def temperature(self):
            return self._temperature.value

        @property
        def heater_on(self):
            return self._temperature.rate > 0

        @property
        def heat_on_temp(self):
            return self._on.limit

        @property
        def heat_off_temp(self):
            return self._off.limit

else:
    # The 4.0.0a2 pre-release job still uses class-level descriptors.
    from mesa.experimental.mesa_signals import HasEmitters, Observable
    from mesa.experimental.states import ContinuousState, Threshold

    class Room(Agent, HasEmitters):
        """Use observable limits for Mesa 4.0.0a2."""

        heat_on_temp = Observable()
        heat_off_temp = Observable()
        rate = Observable()
        temperature = ContinuousState(rate=lambda room: room.rate)
        _on = Threshold(
            state=temperature,
            limit=heat_on_temp,
            callback="start_heating",
            direction="falling",
        )
        _off = Threshold(
            state=temperature,
            limit=heat_off_temp,
            callback="stop_heating",
            direction="rising",
        )

        def __init__(self, model):
            super().__init__(model)
            s = model.scenario
            self.heat_on_temp = s.heat_on_temp
            self.heat_off_temp = s.heat_off_temp
            self.rate = (
                s.heating_rate
                if s.initial_temperature <= s.heat_on_temp
                else s.cooling_rate
            )
            self.temperature = s.initial_temperature

        @property
        def heater_on(self):
            return self.rate > 0

        def start_heating(self):
            self.rate = self.model.scenario.heating_rate

        def stop_heating(self):
            self.rate = self.model.scenario.cooling_rate

        def set_limits(self, low, high):
            """Older thresholds only respond to crossings, not a jump past the room."""
            check_limits(low, high)
            self.heat_on_temp = low
            self.heat_off_temp = high
            if self.temperature <= low:
                self.start_heating()
            elif self.temperature >= high:
                self.stop_heating()
