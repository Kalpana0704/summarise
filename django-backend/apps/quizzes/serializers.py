from rest_framework import serializers


class StrictText(serializers.CharField):
    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail('invalid')
        return super().to_internal_value(data)


def javascript_string_length(value):
    return len(value.encode('utf-16-le', errors='surrogatepass')) // 2


class GenerateSerializer(serializers.Serializer):
    text = StrictText(allow_blank=True, trim_whitespace=False)
    difficulty = serializers.ChoiceField(choices=('easy', 'medium', 'hard'), default='medium')
    title = StrictText(required=False, allow_blank=True, trim_whitespace=False)

    def validate_text(self, text):
        length = javascript_string_length(text)
        if length < 50:
            raise serializers.ValidationError('Story must be at least 50 characters')
        if length > 15000:
            raise serializers.ValidationError('String must contain at most 15000 character(s)')
        return text

    def validate_title(self, title):
        if javascript_string_length(title) > 120:
            raise serializers.ValidationError('String must contain at most 120 character(s)')
        return title


class ScoreSerializer(serializers.Serializer):
    score = serializers.IntegerField(min_value=0, max_value=5)

    def validate(self, attrs):
        if type(self.initial_data.get('score')) not in (int, float):
            raise serializers.ValidationError('Invalid score')
        return attrs


class OptionSerializer(serializers.Serializer):
    letter = serializers.ChoiceField(choices='ABCD')
    text = StrictText()


class QuestionSerializer(serializers.Serializer):
    question = StrictText()
    options = OptionSerializer(many=True, min_length=4, max_length=4)
    correct = serializers.ChoiceField(choices='ABCD')

    def validate_options(self, options):
        if {option['letter'] for option in options} != set('ABCD'):
            raise serializers.ValidationError('Expected one option per letter')
        return options
